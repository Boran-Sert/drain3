//! akshatagarwl/drain3 (this repository).
use drain3::{Config, Drain, Search};
use drain_compare::*;

fn main() {
    let a = args();
    let cfg = Config {
        depth: a.depth,
        sim_threshold: a.st,
        max_children: 100,
        max_clusters: a.opt.get("max_clusters").map(|v| v.parse().unwrap()),
        extra_delimiters: a.opt.get("delims").map(|v| serde_json::from_str(v).unwrap()).unwrap_or_default(),
        ..Config::default()
    };
    if a.mode == "mem" {
        mem("drain3", Drain::new(cfg).unwrap(), |d, l| { d.train(l); }, |d| d.len());
        return;
    }
    if a.mode == "parse" {
        let mut d = Drain::new(cfg).unwrap();
        let ids: Vec<String> = a.lines.iter().map(|l| d.train(l).cluster_id.to_string()).collect();
        let mut cl: Vec<_> = d.clusters().collect();
        cl.sort_by_key(|c| c.id());
        let matches = a.opt.get("match").map(|m| {
            let s = match m.as_str() { "never" => Search::Never, "fallback" => Search::Fallback, _ => Search::Always };
            a.lines.iter().map(|l| d.find_with(l, s).map_or("0".to_string(), |c| c.to_string())).collect()
        });
        print_parse_match(&ids, cl.iter().map(|c| (c.id().to_string(), c.template().to_string())), matches);
    } else {
        bench("drain3 (this crate)", drain3_version(), &a.lines,
            |lines| { let mut d = Drain::new(cfg).unwrap(); for l in lines { d.train(l); } d },
            |d, lines| lines.iter().filter(|l| d.find(l).is_some()).count(),
            |d| d.len());
    }
}
