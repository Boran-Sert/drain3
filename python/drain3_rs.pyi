"""Python binding of the Rust Drain log template miner."""

from collections.abc import Sequence

def cluster_lines(
    lines: list[tuple[bytes, ...]],
    *,
    depth: int = 4,
    sim_threshold: float = 0.4,
    max_children: int = 100,
) -> tuple[list[int], list[int], list[list[int]]]:
    """Cluster tokenized lines; give each line's cluster, cluster sizes and wildcard positions."""

class TokenizedBlock:
    """Lines split into tokens, kept in Rust so that no token becomes a Python object."""

    def __new__(cls, lines: Sequence[bytes], separators: bytes) -> "TokenizedBlock":
        """Split each line at runs of separator bytes; a line may hold any bytes."""

    def __len__(self) -> int:
        """Give the number of lines."""

    def line(self, index: int) -> tuple[tuple[bytes, ...], tuple[bytes, ...]]:
        """Give a line's tokens, and the bytes before each token and after the last one."""

    def cluster(
        self, *, depth: int = 4, sim_threshold: float = 0.4, max_children: int = 100
    ) -> tuple[list[int], list[int], list[list[int]]]:
        """Cluster the lines; give the same result as cluster_lines."""

    def columns(
        self,
        templates: Sequence[tuple[int, Sequence[bytes | None]]],
        line_template_ids: Sequence[int | None],
    ) -> tuple[
        list[int],
        list[int | None],
        list[tuple[bytes, ...]],
        list[tuple[bytes, ...]],
        tuple[bytes, ...],
    ]:
        """Split the lines into columns by their templates, where None marks a variable token.

        Gives the places of the templates that some line fits, in order of first use; each line's
        template id, or None if the line fits no template; the variable columns and the separator
        columns of the used templates; and the lines that fit no template.
        """
