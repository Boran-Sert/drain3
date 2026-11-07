//! vnvo/logdrain (crates.io logdrain). Its per-leaf cluster cap (default 100,
//! LRU) is raised to effectively unlimited to match Drain3's default.
use drain_compare::*;
use logdrain::Miner;

fn main() {
    let a = args();
    let make = || Miner::builder().depth(a.depth).sim_threshold(a.st).max_clusters_per_leaf(1 << 30).build().unwrap();
    if a.mode == "mem" {
        mem("logdrain", make(), |m, l| { m.add(l); }, |m| m.len());
        return;
    }
    if a.mode == "parse" {
        let m = make();
        let ids: Vec<String> = a.lines.iter().map(|l| m.add(l).cluster_id.to_string()).collect();
        print_parse(&ids, m.clusters().iter().map(|c| (c.id().to_string(), c.template().to_string())));
    } else {
        bench("vnvo/logdrain", "0.3.2", &a.lines,
            |lines| { let m = make(); for l in lines { m.add(l); } m },
            |m, lines| lines.iter().filter(|l| m.match_only(l).is_some()).count(),
            |m| m.len());
    }
}
