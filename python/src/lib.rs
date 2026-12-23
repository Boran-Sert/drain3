//! Python binding: clusters a block of tokenized lines in one call.

use drain3::{Config, Drain};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList, PyTuple};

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
    let sizes = drain.clusters().map(|c| c.size()).collect();
    let wildcards = drain
        .clusters()
        .map(|c| (0..c.len()).filter(|&i| c.is_param(i)).collect())
        .collect();
    Ok((ids, sizes, wildcards))
}

/// Python binding of the Rust Drain log template miner.
#[pymodule]
fn drain3_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(cluster_lines, m)?)
}
