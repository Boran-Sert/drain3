"""Tests that TokenizedBlock equals a plain Python tokenizer, cluster_lines and column split."""

import random
import re
from pathlib import Path

import pytest
from drain3_rs import TokenizedBlock, cluster_lines

SEPARATORS = b" \t|\r\n"
RUN = re.compile(b"([" + re.escape(SEPARATORS) + b"]+)")
PIECES = [b"a", b"b", b"07", b"x=1", b"<*>", b"\x00", b"\x85", b"\xa0", b"\xff", b" ", b"  ", b"|"]
PIECES += [b"\t", b"\r\n", b"\n"]


def split(line):
    """Tokens and separators of a line, with an empty separator where the line has none."""
    parts = [b"", *RUN.split(line), b""] if line else [b""]
    parts = parts if len(parts) == 1 or parts[1] else parts[2:]
    parts = parts if len(parts) == 1 or parts[-2] else parts[:-2]
    return tuple(parts[1::2]), tuple(parts[0::2])


def divide(lines, templates, ids):
    """Columns of the lines, built one value at a time."""
    first = {}
    for place, (template_id, tokens) in enumerate(templates):
        first.setdefault(template_id, (place, tokens))
    used, kept, raw, columns = [], [], [], {}
    for line, template_id in zip(lines, ids, strict=True):
        tokens, separators = split(line)
        place, template = first.get(template_id, (None, None))
        if template is None or len(template) != len(tokens) or any(
            c is not None and c != t for c, t in zip(template, tokens, strict=True)
        ):
            kept.append(None)
            raw.append(line)
            continue
        if place not in used:
            used.append(place)
        kept.append(template_id)
        for i, token in enumerate(tokens):
            if template[i] is None:
                columns.setdefault((0, used.index(place), i), []).append(token)
        for i, separator in enumerate(separators):
            columns.setdefault((1, used.index(place), i), []).append(separator)
    values = [[tuple(columns[k]) for k in sorted(columns) if k[0] == kind] for kind in (0, 1)]
    return used, kept, *values, tuple(raw)


@pytest.mark.parametrize("seed", range(10))
def test_random_lines_and_templates(seed):
    """Any lines and any assignment give the tokens, clusters and columns of the plain code."""
    rng = random.Random(seed)
    for _ in range(300):
        lines = [b"".join(rng.choices(PIECES, k=rng.randrange(9))) for _ in range(rng.randrange(12))]
        block = TokenizedBlock(lines, SEPARATORS)
        parts = [split(line) for line in lines]
        assert len(block) == len(lines)
        assert [block.line(i) for i in range(len(lines))] == parts
        assert block.cluster(depth=3) == cluster_lines([tokens for tokens, _ in parts], depth=3)
        templates = [
            (rng.choice([0, 1, -3, 2**40]), [None if rng.random() < 0.5 else t for t in tokens])
            for tokens, _ in rng.sample(parts, min(3, len(parts)))
        ]
        ids = [rng.choice([None, 9, *(i for i, _ in templates)]) for _ in lines]
        assert block.columns(templates, ids) == divide(lines, templates, ids)


def test_bad_input_raises():
    """A missing line, a missing template id and lines that are not bytes are rejected."""
    block = TokenizedBlock([b"a b"], SEPARATORS)
    with pytest.raises(IndexError):
        block.line(1)
    with pytest.raises(ValueError, match="one template id per line"):
        block.columns([], [])
    with pytest.raises(TypeError):
        TokenizedBlock(["a b"], SEPARATORS)


def test_readme_examples():
    """The examples of the README run."""
    readme = (Path(__file__).parents[1] / "README.md").read_text()
    for example in re.findall(r"```python\n(.*?)```", readme, re.DOTALL):
        exec(example, {})
