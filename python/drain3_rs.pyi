"""Python binding of the Rust Drain log template miner."""

def cluster_lines(
    lines: list[tuple[bytes, ...]],
    *,
    depth: int = 4,
    sim_threshold: float = 0.4,
    max_children: int = 100,
) -> tuple[list[int], list[int], list[list[int]]]:
    """Cluster tokenized lines; give each line's cluster, cluster sizes and wildcard positions."""
