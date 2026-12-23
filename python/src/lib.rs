//! Python binding: clusters a block of tokenized lines in one call, or splits, clusters and
//! divides a block into columns without making its tokens Python objects.

use drain3::{Config, Drain};
use pyo3::exceptions::{PyIndexError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList, PyTuple};
use std::collections::HashMap;

/// Whitespace inside a token is moved here so that it does not split the token.
const PRIVATE_USE_START: u32 = 0xE000;

/// Each line's cluster, the cluster sizes and the clusters' wildcard positions.
type Clusters = (Vec<u64>, Vec<u64>, Vec<Vec<usize>>);

/// Latin-1 characters at which Python's `str.split()` splits.
fn is_space(b: u8) -> bool {
    matches!(b, 0x09..=0x0d | 0x1c..=0x20 | 0x85 | 0xa0)
}

/// Append a token to the line as latin-1 text.
fn push_token(line: &mut String, token: &[u8]) {
    for &b in token {
        if is_space(b) {
            line.extend(char::from_u32(PRIVATE_USE_START + u32::from(b)));
        } else {
            line.push(char::from(b));
        }
    }
}

/// Add every cluster's size and wildcard positions to the lines' clusters.
fn clusters(drain: &Drain, ids: Vec<u64>) -> Clusters {
    let sizes = drain.clusters().map(|c| c.size()).collect();
    let wildcards = drain
        .clusters()
        .map(|c| (0..c.len()).filter(|&i| c.is_param(i)).collect())
        .collect();
    (ids, sizes, wildcards)
}

/// Cluster tokenized lines; give each line's cluster, cluster sizes and wildcard positions.
#[pyfunction]
#[pyo3(signature = (lines, *, depth = 4, sim_threshold = 0.4, max_children = 100))]
fn cluster_lines(
    lines: &Bound<'_, PyList>,
    depth: usize,
    sim_threshold: f64,
    max_children: usize,
) -> PyResult<Clusters> {
    let mut drain = Drain::new(Config {
        depth,
        sim_threshold,
        max_children,
        ..Config::default()
    })
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let mut ids = Vec::with_capacity(lines.len());
    let mut text = String::new();
    for line in lines.iter() {
        text.clear();
        for (i, token) in line.cast::<PyTuple>()?.iter().enumerate() {
            let token = token.cast::<PyBytes>()?.as_bytes();
            if token.is_empty() {
                return Err(PyValueError::new_err("tokens must not be empty"));
            }
            if i > 0 {
                text.push(' ');
            }
            push_token(&mut text, token);
        }
        ids.push(drain.train(&text).cluster_id.get() - 1);
    }
    Ok(clusters(&drain, ids))
}

/// Start and end of a piece of the block.
type Span = (usize, usize);

/// Tokens and separators of a line.
type Line<'py> = (Bound<'py, PyTuple>, Bound<'py, PyTuple>);

/// A template's id and tokens, where None marks a variable.
type Template<'py> = (i64, Vec<Option<Bound<'py, PyBytes>>>);

/// Used templates, each line's template, and the variable, separator and raw values.
type Columns<'py> = (
    Vec<usize>,
    Vec<Option<i64>>,
    Vec<Bound<'py, PyTuple>>,
    Vec<Bound<'py, PyTuple>>,
    Bound<'py, PyTuple>,
);

/// Lines split into tokens, kept as positions in the lines' joined bytes.
#[pyclass(frozen)]
struct TokenizedBlock {
    data: Vec<u8>,
    /// Bounds of every line.
    lines: Vec<Span>,
    /// Bounds of every token, line after line.
    tokens: Vec<Span>,
    /// Index of each line's first token, then the number of tokens.
    first: Vec<usize>,
}

/// Values of a column as a tuple; a value equal to the one before shares its object.
fn values<'py>(py: Python<'py>, data: &[u8], spans: &[Span]) -> PyResult<Bound<'py, PyTuple>> {
    let mut last: Option<(&[u8], Bound<'py, PyBytes>)> = None;
    let items: Vec<Bound<'py, PyBytes>> = spans
        .iter()
        .map(|&(start, end)| {
            let value = &data[start..end];
            match &last {
                Some((seen, object)) if *seen == value => object.clone(),
                _ => {
                    let object = PyBytes::new(py, value);
                    last = Some((value, object.clone()));
                    object
                }
            }
        })
        .collect();
    PyTuple::new(py, items)
}

impl TokenizedBlock {
    /// Token bounds of one line.
    fn spans(&self, line: usize) -> &[Span] {
        &self.tokens[self.first[line]..self.first[line + 1]]
    }
}

#[pymethods]
impl TokenizedBlock {
    /// Split each line at runs of separator bytes; a line may hold any bytes.
    #[new]
    fn new(py: Python<'_>, lines: Vec<Bound<'_, PyBytes>>, separators: &[u8]) -> Self {
        let mut data = Vec::with_capacity(lines.iter().map(|line| line.as_bytes().len()).sum());
        let bounds: Vec<Span> = lines
            .iter()
            .map(|line| {
                let start = data.len();
                data.extend_from_slice(line.as_bytes());
                (start, data.len())
            })
            .collect();
        let mut table = [false; 256];
        for &b in separators {
            table[usize::from(b)] = true;
        }
        let (tokens, first) = py.detach(|| {
            let (mut tokens, mut first) = (Vec::new(), vec![0]);
            for &(start, end) in &bounds {
                let mut token = None;
                for (at, &b) in (start..end).zip(&data[start..end]) {
                    match (table[usize::from(b)], token) {
                        (true, Some(from)) => {
                            tokens.push((from, at));
                            token = None;
                        }
                        (false, None) => token = Some(at),
                        _ => {}
                    }
                }
                tokens.extend(token.map(|from| (from, end)));
                first.push(tokens.len());
            }
            (tokens, first)
        });
        Self {
            data,
            lines: bounds,
            tokens,
            first,
        }
    }

    fn __len__(&self) -> usize {
        self.lines.len()
    }

    /// Tokens of one line, and the bytes before each token and after the last one.
    fn line<'py>(&self, py: Python<'py>, index: usize) -> PyResult<Line<'py>> {
        let Some(&(start, end)) = self.lines.get(index) else {
            return Err(PyIndexError::new_err("line index out of range"));
        };
        let tokens = self.spans(index);
        let starts = std::iter::once(start).chain(tokens.iter().map(|&(_, to)| to));
        let ends = tokens.iter().map(|&(from, _)| from).chain([end]);
        let separators: Vec<Span> = starts.zip(ends).collect();
        Ok((
            values(py, &self.data, tokens)?,
            values(py, &self.data, &separators)?,
        ))
    }

    /// Cluster the lines; give each line's cluster, cluster sizes and wildcard positions.
    #[pyo3(signature = (*, depth = 4, sim_threshold = 0.4, max_children = 100))]
    fn cluster(
        &self,
        py: Python<'_>,
        depth: usize,
        sim_threshold: f64,
        max_children: usize,
    ) -> PyResult<Clusters> {
        let mut drain = Drain::new(Config {
            depth,
            sim_threshold,
            max_children,
            ..Config::default()
        })
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
        let data = &self.data;
        Ok(py.detach(move || {
            let mut text = String::new();
            let ids = (0..self.lines.len())
                .map(|line| {
                    text.clear();
                    for (i, &(start, end)) in self.spans(line).iter().enumerate() {
                        if i > 0 {
                            text.push(' ');
                        }
                        push_token(&mut text, &data[start..end]);
                    }
                    drain.train(&text).cluster_id.get() - 1
                })
                .collect();
            clusters(&drain, ids)
        }))
    }

    /// Split the lines into columns by their templates; a line that does not fit stays raw.
    fn columns<'py>(
        &self,
        py: Python<'py>,
        templates: Vec<Template<'py>>,
        line_template_ids: Vec<Option<i64>>,
    ) -> PyResult<Columns<'py>> {
        if line_template_ids.len() != self.lines.len() {
            return Err(PyValueError::new_err("one template id per line is needed"));
        }
        let data = &self.data;
        let mut places = HashMap::new();
        for (place, (id, _)) in templates.iter().enumerate() {
            places.entry(*id).or_insert(place);
        }
        let constants: Vec<Vec<Option<&[u8]>>> = templates
            .iter()
            .map(|(_, tokens)| {
                tokens
                    .iter()
                    .map(|t| t.as_ref().map(|t| t.as_bytes()))
                    .collect()
            })
            .collect();
        let (used, ids, variables, separators, raw) = py.detach(|| {
            let mut used = Vec::new();
            let mut raw: Vec<Span> = Vec::new();
            let mut variables: Vec<Vec<Vec<Span>>> = constants
                .iter()
                .map(|t| vec![Vec::new(); t.iter().filter(|c| c.is_none()).count()])
                .collect();
            let mut separators: Vec<Vec<Vec<Span>>> = vec![Vec::new(); constants.len()];
            let mut ids = line_template_ids;
            for (line, id) in ids.iter_mut().enumerate() {
                let tokens = self.spans(line);
                let (start, end) = self.lines[line];
                let place = id.and_then(|id| places.get(&id).copied()).filter(|&place| {
                    let template = &constants[place];
                    template.len() == tokens.len()
                        && template
                            .iter()
                            .zip(tokens)
                            .all(|(c, &(from, to))| c.is_none_or(|c| c == &data[from..to]))
                });
                let Some(place) = place else {
                    *id = None;
                    raw.push((start, end));
                    continue;
                };
                if separators[place].is_empty() {
                    used.push(place);
                    separators[place] = vec![Vec::new(); tokens.len() + 1];
                }
                let mut before = start;
                let mut variable = 0;
                for (gap, &(from, to)) in tokens.iter().enumerate() {
                    separators[place][gap].push((before, from));
                    if constants[place][gap].is_none() {
                        variables[place][variable].push((from, to));
                        variable += 1;
                    }
                    before = to;
                }
                separators[place][tokens.len()].push((before, end));
            }
            (used, ids, variables, separators, raw)
        });
        let build = |columns: &[Vec<Vec<Span>>]| -> PyResult<Vec<Bound<'py, PyTuple>>> {
            used.iter()
                .flat_map(|&place| &columns[place])
                .map(|spans| values(py, data, spans))
                .collect()
        };
        let (variables, separators) = (build(&variables)?, build(&separators)?);
        let raw = values(py, data, &raw)?;
        Ok((used, ids, variables, separators, raw))
    }
}

/// Python binding of the Rust Drain log template miner.
#[pymodule]
fn drain3_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(cluster_lines, m)?)?;
    m.add_class::<TokenizedBlock>()
}
