"""Pure tests for the Total Edge Length maths (``edge_chain``)."""

from __future__ import annotations

import math
import unittest

from blendmax_blender import edge_chain


def polyline(points, key=lambda index: index):
    """Edges and positions for a chain through ``points`` in order."""

    positions = {key(index): point for index, point in enumerate(points)}
    edges = [(key(index), key(index + 1)) for index in range(len(points) - 1)]
    return edges, positions


def page_face(radius=0.45, curve=0.393, segments=24, flat=2.28):
    """The Storybook page face: a ~50 degree bend of R450 in 24 straight pieces
    adding up to ``curve`` (393 mm), then the 2280 mm flat board."""

    step = 2 * math.asin(curve / segments / (2 * radius))  # each piece = curve / segments
    points = [
        (radius * math.sin(index * step), radius * (1.0 - math.cos(index * step)), 0.0)
        for index in range(segments + 1)
    ]
    end_angle = segments * step
    x, y, _ = points[-1]
    points.append((x + flat * math.cos(end_angle), y + flat * math.sin(end_angle), 0.0))
    return points, curve + flat


class EdgeChainTests(unittest.TestCase):
    def test_one_edge(self):
        edges, positions = polyline([(0, 0, 0), (3, 4, 0)])
        (chain,) = edge_chain.chains(edges, positions)
        self.assertEqual(chain, edge_chain.EdgeChain(5.0, 1, False, False))

    def test_any_number_of_edges_sums_to_the_chain_length(self):
        points, expected = page_face()
        edges, positions = polyline(points)
        (chain,) = edge_chain.chains(edges, positions)
        self.assertEqual(chain.edge_count, 25)
        self.assertAlmostEqual(chain.length, expected, places=12)
        self.assertAlmostEqual(chain.length, 2.673, places=12)
        self.assertFalse(chain.closed)
        self.assertFalse(chain.branched)

    def test_edge_order_and_direction_do_not_matter(self):
        points, expected = page_face()
        edges, positions = polyline(points)
        shuffled = [(b, a) for a, b in reversed(edges)]
        shuffled = shuffled[::2] + shuffled[1::2]
        (chain,) = edge_chain.chains(shuffled, positions)
        self.assertAlmostEqual(chain.length, expected, places=12)

    def test_separate_chains_are_listed_longest_first(self):
        short, short_positions = polyline([(0, 0, 0), (1, 0, 0)], key=lambda i: ("a", i))
        long, long_positions = polyline(
            [(0, 5, 0), (2, 5, 0), (2, 7, 0)], key=lambda i: ("b", i)
        )
        found = edge_chain.chains(short + long, {**short_positions, **long_positions})
        self.assertEqual([chain.length for chain in found], [4.0, 1.0])
        self.assertEqual([chain.edge_count for chain in found], [2, 1])

    def test_vertices_of_different_objects_never_join(self):
        # Same vertex index, same position, but keyed by object: two chains.
        first, first_positions = polyline([(0, 0, 0), (1, 0, 0)], key=lambda i: (0, i))
        second, second_positions = polyline([(0, 0, 0), (2, 0, 0)], key=lambda i: (1, i))
        found = edge_chain.chains(first + second, {**first_positions, **second_positions})
        self.assertEqual(len(found), 2)

    def test_closed_loop(self):
        square = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 0)]
        edges, positions = polyline(square[:-1])
        edges.append((3, 0))
        (chain,) = edge_chain.chains(edges, positions)
        self.assertEqual(chain, edge_chain.EdgeChain(4.0, 4, True, False))

    def test_branch_is_one_chain_flagged_branched(self):
        positions = {0: (0, 0, 0), 1: (1, 0, 0), 2: (2, 0, 0), 3: (1, 1, 0)}
        (chain,) = edge_chain.chains([(0, 1), (1, 2), (1, 3)], positions)
        self.assertEqual(chain, edge_chain.EdgeChain(3.0, 3, False, True))

    def test_degenerate_edges_are_ignored_and_empty_selection_gives_nothing(self):
        self.assertEqual(edge_chain.chains([(0, 0)], {0: (0, 0, 0)}), ())
        self.assertEqual(edge_chain.chains([], {}), ())


class LengthFormatterTests(unittest.TestCase):
    def test_metric_units_follow_the_scene_length_unit_and_unit_scale(self):
        fmt = edge_chain.length_formatter
        self.assertEqual(fmt("METRIC", "MILLIMETERS", 1.0)(2.67296), "2673.0 mm")
        self.assertEqual(fmt("METRIC", "MILLIMETERS", 0.001)(2672.96), "2673.0 mm")
        self.assertEqual(fmt("METRIC", "CENTIMETERS", 1.0)(2.67296), "267.30 cm")
        self.assertEqual(fmt("METRIC", "METERS", 1.0)(2.67296), "2.6730 m")

    def test_imperial_units(self):
        fmt = edge_chain.length_formatter
        self.assertEqual(fmt("IMPERIAL", "INCHES", 1.0)(0.0254 * 105.25), "105.250 in")
        self.assertEqual(fmt("IMPERIAL", "FEET", 1.0)(0.3048 * 12), "12.0000 ft")

    def test_unit_system_none_shows_blender_units(self):
        self.assertEqual(edge_chain.length_formatter("NONE", "ADAPTIVE", 1.0)(2.5), "2.5000")

    def test_adaptive_uses_blenders_formatting_when_given(self):
        fmt = edge_chain.length_formatter("METRIC", "ADAPTIVE", 1.0, lambda v: "<{0}>".format(v))
        self.assertEqual(fmt(2.0), "<2.0>")
        self.assertEqual(edge_chain.length_formatter("METRIC", "ADAPTIVE", 1.0)(2.0), "2.0000 m")


class ReadoutTests(unittest.TestCase):
    fmt = staticmethod(edge_chain.length_formatter("METRIC", "MILLIMETERS", 1.0))

    def test_nothing_selected(self):
        self.assertEqual(
            edge_chain.readout_lines((), self.fmt),
            ["Total edge length: no edges selected"],
        )

    def test_one_chain_is_one_line(self):
        points, _ = page_face()
        edges, positions = polyline(points)
        self.assertEqual(
            edge_chain.readout_lines(edge_chain.chains(edges, positions), self.fmt),
            ["Total edge length: 2673.0 mm (25 edges)"],
        )

    def test_several_chains_show_the_total_then_each_chain(self):
        found = (
            edge_chain.EdgeChain(2.6730, 25, False, False),
            edge_chain.EdgeChain(0.8, 4, True, False),
            edge_chain.EdgeChain(0.001, 1, False, False),
        )
        self.assertEqual(
            edge_chain.readout_lines(found, self.fmt),
            [
                "Total edge length: 3474.0 mm (30 edges)",
                "Chain 1: 2673.0 mm (25 edges)",
                "Chain 2: 800.0 mm (4 edges, closed)",
                "Chain 3: 1.0 mm (1 edge)",
            ],
        )

    def test_long_chain_lists_are_folded(self):
        found = tuple(edge_chain.EdgeChain(1.0, 1, False, False) for _ in range(11))
        lines = edge_chain.readout_lines(found, self.fmt)
        self.assertEqual(lines[0], "Total edge length: 11000.0 mm (11 edges)")
        self.assertEqual(len(lines), 1 + edge_chain.MAX_CHAIN_LINES + 1)
        self.assertEqual(lines[-1], "... 3 more chains")


if __name__ == "__main__":
    unittest.main()
