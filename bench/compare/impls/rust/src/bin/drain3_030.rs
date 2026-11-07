//! drain3 0.3.0 from crates.io (the previous release of this crate).
use drain3_030::{Config, Matcher, Template};
use drain_compare::*;

fn render(t: &Template) -> String {
    let mut dense = t.tokens().iter();
    (0..t.token_count())
        .map(|i| if t.is_param(i) { "<*>".to_string() } else { dense.next().unwrap().to_string() })
        .collect::<Vec<_>>()
        .join(" ")
}

fn main() {
    let a = args();
    let cfg = Config {
        depth: a.depth, similarity_threshold: a.st, max_children: 100,
        max_tokens: 1 << 20, max_bytes: 1 << 30, ..Config::default()
    };
    if a.mode == "mem" {
        mem("drain3 0.3.0", Matcher::new(cfg), |m, l| { let _ = m.add_log_message(l); }, |m| { let mut n = 0; while m.template_for_id(n + 1).is_some() { n += 1; } n });
        return;
    }
    if a.mode == "parse" {
        let mut m = Matcher::new(cfg);
        let ids: Vec<String> = a.lines.iter()
            .map(|l| m.add_log_message(l).map(|t| t.id().to_string()).unwrap_or_else(|_| "ERR".into()))
            .collect();
        let mut ts: Vec<(String, String)> = Vec::new();
        let mut id = 1;
        while let Some(t) = m.template_for_id(id) { ts.push((id.to_string(), render(&t))); id += 1; }
        print_parse(&ids, ts);
    } else {
        bench("drain3 0.3.0", "0.3.0", &a.lines,
            |lines| drain3_030::train(lines, cfg).unwrap(),
            |m, lines| lines.iter().filter(|l| m.match_id(l).is_some()).count(),
            |m| m.templates().len());
    }
}
