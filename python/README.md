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

## Blocks of raw lines

`TokenizedBlock` splits the lines itself and keeps the tokens in Rust, so that only the values of
the columns become Python objects.

```python
from drain3_rs import TokenizedBlock

block = TokenizedBlock([b"user alice in\n", b"user bob in\n", b"disk full\n"], b" \n")
assert block.line(0) == ((b"user", b"alice", b"in"), (b"", b" ", b" ", b"\n"))
clusters, sizes, wildcards = block.cluster(depth=4, sim_threshold=0.4, max_children=100)
assert clusters == [0, 0, 1]

used, ids, variables, separators, raw = block.columns([(7, (b"user", None, b"in"))], [7, 7, None])
assert used == [0]                                  # places of the templates some line fits
assert ids == [7, 7, None]                          # None for a line that fits no template
assert variables == [(b"alice", b"bob")]            # one tuple per variable of a used template
assert separators[-1] == (b"\n", b"\n")             # tokens + 1 tuples per used template
assert raw == (b"disk full\n",)
```

Lines may hold any bytes, and the tokens, separators and raw lines keep every one of them.

## Build

```sh
pip install maturin
maturin build --release
```

Pushing a `python-v<version>` tag builds the wheels and attaches them to a GitHub release.
