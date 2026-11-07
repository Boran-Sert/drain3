# Drain implementations compared

This harness feeds the same inputs, with the same settings, to each Drain
implementation. Each one runs as a separate process behind one small runner
protocol. Results are in [`results/results.md`](results/results.md).

```sh
./fetch.sh                  # Loghub-2k CSVs + BGL.log (4,747,963 lines) into data/
python3 prepare.py          # data/prep/<DS>.txt (masked content) + .truth
python3 run.py build        # Rust runners -> bin/, Go -> impls/go/drain-go, npm, .venv with drain3==0.9.11
python3 run.py accuracy     # Loghub-2k grouping/parsing accuracy, identity with logpai/Drain3
python3 run.py throughput   # BGL train + match time (best of 5, each run waits for a quiet machine)
python3 run.py memory       # BGL peak RSS with streamed training
python3 run.py report       # results/results.md, train.svg, match.svg
python3 parity.py --raw     # cluster-by-cluster parity with logpai/Drain3 (96 cases)
```

Requirements: Rust, Go, Node, and [uv](https://docs.astral.sh/uv/) for Python.

## Settings

- **Accuracy.** Each dataset uses its logparser Drain benchmark setting
  (`settings.py`): `depth`, `st`, and the masking regexes. Those regexes are
  applied once, in `prepare.py`, and every implementation gets the same
  pre-masked lines. Other options use Drain3 defaults: `max_children=100`, no
  `max_clusters`, no extra delimiters, `parametrize_numeric_tokens` on.
  - GA is Loghub's grouping accuracy.
  - PA is the share of lines whose template equals the ground truth.
  - "identical to logpai/Drain3" means the same partition of lines and the
    same final templates.
- **Throughput.** Raw BGL, Drain3 defaults (`depth=4`, `sim_th=0.4`,
  `max_children=100`), no masking.
  - Lines are loaded into memory first and are not timed.
  - Best of 5 runs. Each run first waits until the 1-minute load average is below 6. Implementations slower than 60 s get 1 run.
  - *train* calls the training function on every line in order.
  - *match* then matches every line against the trained model (Drain3's
    `match`, threshold 1).
- **Memory.** Peak RSS of a process that streams BGL from disk into training,
  without keeping the lines. `axiomhq/drain3` can only train on a batch, so its
  number includes the input.

## Runners

`<runner> parse|bench|load|mem FILE DEPTH ST [key=value...]`

- `parse`
  - Prints one cluster key per line, then `#TEMPLATES`, then `key<TAB>template`.
  - Options: `max_clusters=N`, `delims=<json list>`, `match=never|fallback|always`.
- `bench` prints JSON timings.
- `mem` prints the baseline and peak RSS.

| runner | implementation | notes |
|---|---|---|
| `impls/rust` `drain3` | this crate | |
| `impls/rust` `drain3_030` | drain3 0.3.0 | the previous release; `max_tokens`/`max_bytes` raised so no line is rejected |
| `impls/rust` `logdrain` | vnvo/logdrain 0.3.2 | per-leaf cluster cap raised to unlimited |
| `impls/rust` `drain_rs` | benwtrent/drain-rs 0.3.0 | `max_depth = depth - 3` (same tree depth). No cluster ids, so lines are assigned by matching after training |
| `impls/python/run.py` | logpai/Drain3 0.9.11 | the `Drain` core class, without `TemplateMiner` overhead |
| `impls/go` | faceair/drain, Jaeyo/go-drain3 v0.1.2, PalanQu/LoggingDrain, kloudmate/drain3, axiomhq/drain3 | PalanQu's `[*]` wildcard is rewritten to `<*>`. axiomhq is batch-only (`TrainWithConfig`), so lines are assigned by matching, and `MaxTokens`/`MaxBytes` are unlimited |
| `impls/node/run.mjs` | drain3-js 1.1.0 | has no match API |

[benwtrent/drainrs](https://github.com/benwtrent/drainrs) is not included because it needs nightly Rust.
No maintained Java port with a library API was found, and Java was not installed on the benchmark machine.
