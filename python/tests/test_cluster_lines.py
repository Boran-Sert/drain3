"""Tests that cluster_lines gives the same clusters and templates as logpai/Drain3."""

import random

import pytest
from drain3.drain import Drain
from drain3_rs import cluster_lines

SPACES = {ord(c): 0xE000 + ord(c) for c in "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0"}
WORDS = [bytes([b]) for b in range(256)] + [
    b"foo", b"bar", b"x1", b"07", b"<*>", b"<*>x", b"a b", b"\xc2\xbd", b"\xff\x00", b"\xa0q",
]


def reference(lines, depth, sim_threshold, max_children):
    """Cluster the lines one by one with logpai/Drain3."""
    drain = Drain(depth=depth, sim_th=sim_threshold, max_children=max_children)
    ids = [
        drain.add_log_message(
            " ".join(t.decode("latin-1").translate(SPACES) for t in line)
        )[0].cluster_id - 1
        for line in lines
    ]
    clusters = list(drain.clusters)
    wildcards = [
        [i for i, token in enumerate(c.log_template_tokens) if token == drain.param_str]
        for c in clusters
    ]
    return ids, [c.size for c in clusters], wildcards


@pytest.mark.parametrize("settings", [(3, 0.42, 226), (4, 0.4, 100), (6, 0.5, 5)])
@pytest.mark.parametrize("seed", range(20))
def test_same_as_drain3(seed, settings):
    """Random lines over few and over all byte values cluster as in Drain3."""
    rng = random.Random(seed)
    words = rng.sample(WORDS, 12) if seed % 2 else WORDS
    lines = [tuple(rng.choices(words, k=rng.randint(0, 6))) for _ in range(1500)]
    depth, sim_threshold, max_children = settings
    got = cluster_lines(
        lines, depth=depth, sim_threshold=sim_threshold, max_children=max_children
    )
    assert got == reference(lines, *settings)


def test_no_lines():
    """An empty block has no clusters."""
    assert cluster_lines([]) == ([], [], [])


def test_bad_input_raises():
    """Empty tokens, bad settings and tokens that are not bytes are rejected."""
    with pytest.raises(ValueError, match="empty"):
        cluster_lines([(b"a", b"")])
    with pytest.raises(ValueError, match="depth"):
        cluster_lines([], depth=2)
    with pytest.raises(TypeError):
        cluster_lines([("a",)])
