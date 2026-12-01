"""Pure edge-chain lengths for BlendMax > Edge > Total Edge Length.

Selected edges are grouped into chains (edges joined through shared vertices)
and each chain's length is summed. Nothing here imports Blender, so the maths
is tested with ordinary Python; ``blender_edge_chain`` reads the selection and
draws the readout.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Hashable, Iterable, Mapping, Sequence


Point = Sequence[float]

# Readout lines past this many chains are folded into one "... more" line.
MAX_CHAIN_LINES = 8

# Fixed display units: (metres per unit, suffix, decimals). The decimals keep
# about 0.1 mm of resolution in every unit.
_UNITS = {
    "MICROMETERS": (1e-6, "µm", 0),
    "MILLIMETERS": (1e-3, "mm", 1),
    "CENTIMETERS": (1e-2, "cm", 2),
    "METERS": (1.0, "m", 4),
    "KILOMETERS": (1e3, "km", 7),
    "THOU": (2.54e-5, "thou", 1),
    "INCHES": (0.0254, "in", 3),
    "FEET": (0.3048, "ft", 4),
    "MILES": (1609.344, "mi", 7),
}


@dataclass(frozen=True)
class EdgeChain:
    """One group of selected edges joined through shared vertices."""

    length: float
    edge_count: int
    closed: bool
    branched: bool


def chains(
    edges: Iterable[tuple[Hashable, Hashable]],
    positions: Mapping[Hashable, Point],
) -> tuple[EdgeChain, ...]:
    """Group ``edges`` into connected chains, longest first.

    ``edges`` are pairs of vertex keys and ``positions`` maps each key to a
    world-space point. Keys only need to be hashable: callers that read
    several objects use ``(object_index, vertex_index)`` so separate objects
    never join, even where their vertices touch. A chain is ``closed`` when
    every vertex has exactly two of its edges (a loop) and ``branched`` when
    any vertex has three or more.
    """

    edge_list = [(a, b) for a, b in edges if a != b]
    parent: dict[Hashable, Hashable] = {}

    def find(key):
        parent.setdefault(key, key)
        root = key
        while parent[root] != root:
            root = parent[root]
        while parent[key] != root:  # path compression
            parent[key], key = root, parent[key]
        return root

    for a, b in edge_list:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    lengths: dict[Hashable, float] = {}
    counts: dict[Hashable, int] = {}
    degree: dict[Hashable, int] = {}
    for a, b in edge_list:
        root = find(a)
        lengths[root] = lengths.get(root, 0.0) + math.dist(positions[a], positions[b])
        counts[root] = counts.get(root, 0) + 1
        degree[a] = degree.get(a, 0) + 1
        degree[b] = degree.get(b, 0) + 1

    degrees_by_root: dict[Hashable, list[int]] = {}
    for key, value in degree.items():
        degrees_by_root.setdefault(find(key), []).append(value)

    result = [
        EdgeChain(
            length=lengths[root],
            edge_count=counts[root],
            closed=all(value == 2 for value in degrees_by_root[root]),
            branched=any(value > 2 for value in degrees_by_root[root]),
        )
        for root in lengths
    ]
    result.sort(key=lambda chain: chain.length, reverse=True)
    return tuple(result)


def length_formatter(
    system: str,
    length_unit: str,
    scale_length: float,
    adaptive: Callable[[float], str] | None = None,
) -> Callable[[float], str]:
    """Return a function that turns a Blender-unit length into display text.

    Follows the scene's Units panel: the value in metres is the Blender-unit
    value times Unit Scale, shown in the chosen Length unit. Unit System None
    shows plain Blender units. An Adaptive length unit uses ``adaptive``
    (Blender's own unit formatting) when given, else metres or feet.
    """

    scale = scale_length if scale_length > 0 else 1.0
    if system == "NONE":
        return lambda value: "{0:.4f}".format(value)
    if length_unit not in _UNITS:
        if adaptive is not None:
            return adaptive
        length_unit = "FEET" if system == "IMPERIAL" else "METERS"
    per_unit, suffix, decimals = _UNITS[length_unit]
    return lambda value: "{0:.{1}f} {2}".format(value * scale / per_unit, decimals, suffix)


def _describe(chain: EdgeChain, fmt: Callable[[float], str]) -> str:
    text = "{0} ({1} edge{2}".format(
        fmt(chain.length), chain.edge_count, "" if chain.edge_count == 1 else "s"
    )
    if chain.closed:
        text += ", closed"
    if chain.branched:
        text += ", branched"
    return text + ")"


def readout_lines(found: Sequence[EdgeChain], fmt: Callable[[float], str]) -> list[str]:
    """Lines for the viewport readout: the total first, then one per chain."""

    if not found:
        return ["Total edge length: no edges selected"]
    edge_count = sum(chain.edge_count for chain in found)
    total = EdgeChain(
        length=sum(chain.length for chain in found),
        edge_count=edge_count,
        closed=len(found) == 1 and found[0].closed,
        branched=len(found) == 1 and found[0].branched,
    )
    lines = ["Total edge length: " + _describe(total, fmt)]
    if len(found) == 1:
        return lines
    shown = found[:MAX_CHAIN_LINES]
    lines += [
        "Chain {0}: {1}".format(index, _describe(chain, fmt))
        for index, chain in enumerate(shown, start=1)
    ]
    if len(found) > len(shown):
        lines.append("... {0} more chains".format(len(found) - len(shown)))
    return lines
