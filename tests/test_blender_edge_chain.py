"""Blender-side contract tests for BlendMax > Edge > Total Edge Length.

``blender_edge_chain`` runs against a small fake ``bpy``/``bmesh``/``blf``. The
maths is covered in ``test_edge_chain.py``; these tests cover the glue: the
switch property, the draw and depsgraph handlers, reading the selected edges
in world space, the cache, and what the draw callback writes. Real drawing and
selection updates are host tests (``BLENDER_IMPORTER_TEST_MATRIX.md``).
"""

from __future__ import annotations

import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

try:
    from fakes import FakeMatrix, FakeVector, load_blender_module
except ImportError:  # dotted-module invocation from the repository root
    from tests.fakes import FakeMatrix, FakeVector, load_blender_module


class FakeWindowManager:
    pass


class FakeSpaceView3D:
    added = []
    removed = []

    @classmethod
    def draw_handler_add(cls, callback, args, region, kind):
        cls.added.append((callback, args, region, kind))
        return "handle-{0}".format(len(cls.added))

    @classmethod
    def draw_handler_remove(cls, handle, region):
        cls.removed.append((handle, region))


def make_bpy():
    fake = ModuleType("bpy")
    FakeSpaceView3D.added, FakeSpaceView3D.removed = [], []
    for name in [n for n in vars(FakeWindowManager) if n.startswith("blendmax_")]:
        delattr(FakeWindowManager, name)
    fake.types = SimpleNamespace(WindowManager=FakeWindowManager, SpaceView3D=FakeSpaceView3D)
    fake.props = SimpleNamespace(BoolProperty=lambda **kwargs: dict(kwargs))
    fake.app = SimpleNamespace(
        handlers=SimpleNamespace(depsgraph_update_post=[], persistent=lambda func: func)
    )
    fake.utils = SimpleNamespace(
        units=SimpleNamespace(to_string=lambda *args, **kwargs: "adaptive")
    )
    fake.context = None
    return fake


class FakeVert:
    """Hashable like a real BMVert (checked in Blender 5.3), keyed by identity."""

    def __init__(self, co):
        self.co = co


def fake_vert(x, y, z):
    return FakeVert(FakeVector((x, y, z)))


def fake_mesh_object(verts, selected_edges, unselected_edges=(), matrix=None):
    edges = [SimpleNamespace(select=True, verts=(verts[a], verts[b])) for a, b in selected_edges]
    edges += [SimpleNamespace(select=False, verts=(verts[a], verts[b])) for a, b in unselected_edges]
    bm = SimpleNamespace(edges=edges)
    return SimpleNamespace(
        type="MESH",
        data=SimpleNamespace(bm=bm),
        matrix_world=matrix or FakeMatrix.identity(),
    )


def fake_bmesh():
    module = ModuleType("bmesh")
    module.from_edit_mesh = lambda mesh: mesh.bm
    return module


class FakeScene:
    def __init__(self, length_unit="MILLIMETERS", scale_length=1.0):
        self.unit_settings = SimpleNamespace(
            system="METRIC", length_unit=length_unit, scale_length=scale_length
        )

    def as_pointer(self):
        return id(self)


scene = FakeScene


class EdgeChainGlueTests(unittest.TestCase):
    def setUp(self):
        self.bpy = make_bpy()
        self.module = load_blender_module("blender_edge_chain.py", vector=FakeVector, bpy=self.bpy)

    def test_register_adds_the_switch_and_handlers_and_unregister_removes_them(self):
        module, bpy = self.module, self.bpy
        module.register()
        prop = getattr(bpy.types.WindowManager, module.PROP)
        self.assertEqual(prop["name"], "Total Edge Length")
        self.assertIs(prop["default"], False)
        self.assertIs(prop["update"], module._on_toggle)
        self.assertEqual(
            FakeSpaceView3D.added, [(module._draw, (), "WINDOW", "POST_PIXEL")]
        )
        self.assertEqual(bpy.app.handlers.depsgraph_update_post, [module._mark_dirty])

        module.unregister()
        self.assertFalse(hasattr(bpy.types.WindowManager, module.PROP))
        self.assertEqual(FakeSpaceView3D.removed, [("handle-1", "WINDOW")])
        self.assertEqual(bpy.app.handlers.depsgraph_update_post, [])

    def test_selected_edges_are_read_in_world_space_per_object(self):
        verts = [fake_vert(0, 0, 0), fake_vert(1, 0, 0), fake_vert(1, 1, 0), fake_vert(5, 5, 5)]
        scaled = fake_mesh_object(
            verts,
            selected_edges=[(0, 1), (1, 2)],
            unselected_edges=[(2, 3)],
            matrix=FakeMatrix.translation_scale((10, 0, 0), (2, 2, 2)),
        )
        other_verts = [fake_vert(0, 0, 0), fake_vert(0, 0, 3)]
        other = fake_mesh_object(other_verts, selected_edges=[(0, 1)])
        not_a_mesh = SimpleNamespace(type="CURVE")
        context = SimpleNamespace(objects_in_mode_unique_data=[scaled, not_a_mesh, other])

        with patch.dict(sys.modules, {"bmesh": fake_bmesh()}):
            found = self.module.collect_chains(context)

        self.assertEqual([(chain.length, chain.edge_count) for chain in found], [(4.0, 2), (3.0, 1)])

    def test_readout_is_cached_until_the_depsgraph_updates(self):
        module = self.module
        calls = []
        module.collect_chains = lambda context: calls.append(context) or ()
        context = SimpleNamespace(scene=scene())
        module._state["dirty"] = True

        self.assertEqual(module.readout(context), ["Total edge length: no edges selected"])
        module.readout(context)
        self.assertEqual(len(calls), 1)
        module._mark_dirty(None, None)
        module.readout(context)
        self.assertEqual(len(calls), 2)

    def _counting_collect(self):
        calls = []
        self.module.collect_chains = lambda context: calls.append(context) or (
            self.module.edge_chain.EdgeChain(2.673, 25, False, False),
        )
        self.module._state["dirty"] = True
        return calls

    def test_a_units_panel_change_rebuilds_the_readout_without_a_depsgraph_update(self):
        # Units properties only send a window redraw (no ID tag), so the
        # depsgraph handler never runs for them (PR #68 review).
        calls = self._counting_collect()
        context = SimpleNamespace(scene=scene())
        self.assertEqual(self.module.readout(context), ["Total edge length: 2673.0 mm (25 edges)"])

        context.scene.unit_settings.length_unit = "CENTIMETERS"
        self.assertEqual(self.module.readout(context), ["Total edge length: 267.30 cm (25 edges)"])
        context.scene.unit_settings.scale_length = 0.001
        self.assertEqual(self.module.readout(context), ["Total edge length: 0.27 cm (25 edges)"])
        self.assertEqual(len(calls), 3)
        self.module.readout(context)
        self.assertEqual(len(calls), 3)

    def test_a_viewport_of_another_scene_does_not_reuse_the_cached_lines(self):
        calls = self._counting_collect()
        self.module.readout(SimpleNamespace(scene=scene()))
        self.assertEqual(
            self.module.readout(SimpleNamespace(scene=scene("METERS"))),
            ["Total edge length: 2.6730 m (25 edges)"],
        )
        self.assertEqual(len(calls), 2)

    def test_scene_formatter_follows_the_units_panel(self):
        self.assertEqual(self.module.scene_formatter(scene())(2.673), "2673.0 mm")
        self.assertEqual(self.module.scene_formatter(scene("ADAPTIVE"))(2.673), "adaptive")

    def _context(self, enabled, mode="EDIT_MESH"):
        window_manager = FakeWindowManager()
        setattr(window_manager, self.module.PROP, enabled)
        return SimpleNamespace(
            window_manager=window_manager,
            mode=mode,
            scene=scene(),
            region=SimpleNamespace(width=1000),
            area=SimpleNamespace(regions=[SimpleNamespace(type="UI", width=300)]),
            preferences=SimpleNamespace(
                system=SimpleNamespace(ui_scale=1.0, use_region_overlap=True)
            ),
        )

    def _draw(self, context, lines):
        drawn = []
        blf = ModuleType("blf")
        blf.SHADOW = 4
        for name in ("size", "color", "enable", "disable", "shadow", "shadow_offset"):
            setattr(blf, name, lambda *args: None)
        blf.dimensions = lambda font, text: (float(len(text)), 10.0)
        position = {}
        blf.position = lambda font, x, y, z: position.update(x=x, y=y)
        blf.draw = lambda font, text: drawn.append((text, position["x"], position["y"]))
        self.module.readout = lambda _context: lines
        self.bpy.context = context
        with patch.dict(sys.modules, {"blf": blf}):
            self.module._draw()
        return drawn

    def test_draw_does_nothing_while_switched_off_or_outside_edit_mode(self):
        self.assertEqual(self._draw(self._context(False), ["x"]), [])
        self.assertEqual(self._draw(self._context(True, mode="OBJECT"), ["x"]), [])

    def test_draw_writes_the_total_on_top_right_aligned_left_of_the_sidebar(self):
        drawn = self._draw(self._context(True), ["Total edge length: 2", "Chain 1: 1"])
        right = 1000 - 300 - self.module._MARGIN
        self.assertEqual(
            drawn,
            [
                ("Chain 1: 1", right - len("Chain 1: 1"), self.module._MARGIN),
                (
                    "Total edge length: 2",
                    right - len("Total edge length: 2"),
                    self.module._MARGIN + self.module._LINE_HEIGHT,
                ),
            ],
        )


if __name__ == "__main__":
    unittest.main()
