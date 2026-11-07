//! Shared runner protocol (see bench/compare/README.md).
use std::time::Instant;

pub struct Args {
    pub opt: std::collections::HashMap<String, String>,
    pub mode: String,
    pub lines: Vec<String>,
    pub depth: usize,
    pub st: f64,
}

pub fn args() -> Args {
    let a: Vec<String> = std::env::args().collect();
    let opt = a[5..].iter().filter_map(|kv| kv.split_once('=')).map(|(k, v)| (k.to_string(), v.to_string())).collect();
    if a[1] == "mem" {
        // Streamed: lines are not kept, so peak RSS is the parser's.
        return Args { opt, mode: a[1].clone(), lines: Vec::new(), depth: a[3].parse().unwrap(), st: a[4].parse().unwrap() };
    }
    let raw = std::fs::read(&a[2]).expect("read input");
    let text = String::from_utf8_lossy(&raw);
    let mut lines: Vec<String> = text.split('\n').map(str::to_string).collect();
    if lines.last().is_some_and(|l| l.is_empty()) {
        lines.pop();
    }
    if a[1] == "load" {
        println!("{{\"rss_peak\": {}, \"lines\": {}}}", maxrss(), lines.len());
        std::process::exit(0);
    }
    Args {
        opt,
        mode: a[1].clone(),
        lines,
        depth: a[3].parse().unwrap(),
        st: a[4].parse().unwrap(),
    }
}

pub fn maxrss() -> u64 {
    let mut ru: libc::rusage = unsafe { std::mem::zeroed() };
    unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut ru) };
    let v = ru.ru_maxrss as u64;
    if cfg!(target_os = "macos") { v } else { v * 1024 }
}

/// Print per-line cluster keys and the final templates.
pub fn print_parse(ids: &[String], templates: impl IntoIterator<Item = (String, String)>) {
    print_parse_match(ids, templates, None)
}

pub fn print_parse_match(ids: &[String], templates: impl IntoIterator<Item = (String, String)>, matches: Option<Vec<String>>) {
    use std::io::Write;
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for id in ids {
        writeln!(out, "{id}").unwrap();
    }
    writeln!(out, "#TEMPLATES").unwrap();
    for (id, t) in templates {
        writeln!(out, "{id}\t{t}").unwrap();
    }
    if let Some(m) = matches {
        writeln!(out, "#MATCH").unwrap();
        for id in m {
            writeln!(out, "{id}").unwrap();
        }
    }
}

/// Time `train` then `match`, print the JSON result.
pub fn bench<S>(
    name: &str,
    version: &str,
    lines: &[String],
    train: impl FnOnce(&[String]) -> S,
    matcher: impl FnOnce(&S, &[String]) -> usize,
    clusters: impl FnOnce(&S) -> usize,
) {
    let rss0 = maxrss();
    let t0 = Instant::now();
    let state = train(lines);
    let t1 = Instant::now();
    let matched = matcher(&state, lines);
    let t2 = Instant::now();
    let rss1 = maxrss();
    let n = clusters(&state);
    println!(
        "{}",
        serde_json::json!({
            "impl": name, "version": version, "lines": lines.len(),
            "train_s": (t1 - t0).as_secs_f64(), "match_s": (t2 - t1).as_secs_f64(),
            "clusters": n, "matched": matched, "rss_before": rss0, "rss_peak": rss1,
        })
    );
}

/// Train on FILE line by line without keeping the lines; print baseline and
/// peak RSS.
pub fn mem<S>(name: &str, mut state: S, mut train: impl FnMut(&mut S, &str), clusters: impl FnOnce(&S) -> usize) {
    use std::io::BufRead;
    let path = std::env::args().nth(2).unwrap();
    let rss0 = maxrss();
    let mut r = std::io::BufReader::with_capacity(1 << 16, std::fs::File::open(path).unwrap());
    let mut buf = Vec::new();
    let mut lines = 0usize;
    loop {
        buf.clear();
        if r.read_until(b'\n', &mut buf).unwrap() == 0 {
            break;
        }
        if buf.last() == Some(&b'\n') {
            buf.pop();
        }
        train(&mut state, &String::from_utf8_lossy(&buf));
        lines += 1;
    }
    println!("{}", serde_json::json!({"impl": name, "lines": lines, "clusters": clusters(&state), "rss_base": rss0, "rss_peak": maxrss()}));
}

/// Version of the drain3 crate under test, read from its Cargo.toml.
pub const DRAIN3_VERSION: &str = {
    const TOML: &str = include_str!("../../../../../Cargo.toml");
    TOML
};

pub fn drain3_version() -> &'static str {
    DRAIN3_VERSION
        .lines()
        .find_map(|l| l.strip_prefix("version = \""))
        .and_then(|l| l.strip_suffix('"'))
        .unwrap_or("?")
}
