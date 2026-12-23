# drain3-rs

Python binding of the Rust `drain3` crate, for clustering a whole block of already tokenized
lines in one call.

```python
from drain3_rs import cluster_lines

lines = [(b"connected", b"to", b"10.0.0.1"), (b"connected", b"to", b"10.0.0.2")]
clusters, sizes, wildcards = cluster_lines(lines, depth=4, sim_threshold=0.4, max_children=100)
assert clusters == [0, 0]     # cluster of each line, numbered from 0 in order of creation
assert sizes == [2]           # number of lines in each cluster
assert wildcards == [[2]]     # wildcard positions of each cluster's final template
```

Tokens are `bytes` and are read as latin-1, so any byte is accepted. Whitespace inside a token
does not split it. An empty token raises `ValueError`.

The result is the same as feeding the lines one by one to `Drain.add_log_message` of
[logpai/Drain3](https://github.com/logpai/Drain3) 0.9.11; `tests/` checks this on random input.

## Build

```sh
pip install maturin
maturin build --release
```

Pushing a `python-v<version>` tag builds the wheels and attaches them to a GitHub release.
