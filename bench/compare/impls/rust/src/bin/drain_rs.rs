//! benwtrent/drain-rs (crates.io drain-rs). Returns cluster references without
//! ids, so lines are assigned by matching after training (`log_group`); a line
//! that does not match keeps the template it was trained into.
use drain_compare::*;
use drain_rs::DrainTree;

fn main() {
    let a = args();
    // drain-rs keys max_depth+1 tokens; Drain3 depth d keys d-2 tokens.
    let make = || DrainTree::new().max_depth((a.depth - 3) as u16).max_children(100).min_similarity(a.st as f32);
    if a.mode == "mem" {
        mem("drain-rs", make(), |d, l| { d.add_log_line(l); }, |d| d.log_groups().len());
        return;
    }
    if a.mode == "parse" {
        let mut d = make();
        let trained: Vec<String> = a.lines.iter().map(|l| d.add_log_line(l).map(|c| c.as_string()).unwrap_or_default()).collect();
        let ids: Vec<String> = a.lines.iter().zip(&trained)
            .map(|(l, t)| d.log_group(l).map(|c| c.as_string()).unwrap_or_else(|| t.clone()))
            .collect();
        // Keys are templates, so the template table is the identity.
        let mut ts: Vec<String> = ids.clone();
        ts.sort();
        ts.dedup();
        print_parse(&ids, ts.into_iter().map(|t| (t.clone(), t)));
    } else {
        bench("benwtrent/drain-rs", "0.3.0", &a.lines,
            |lines| { let mut d = make(); for l in lines { d.add_log_line(l); } d },
            |d, lines| lines.iter().filter(|l| d.log_group(l).is_some()).count(),
            |d| d.log_groups().len());
    }
}
