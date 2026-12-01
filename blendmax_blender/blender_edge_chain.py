"""Blender side of BlendMax > Edge > Total Edge Length.

A switch in the BlendMax menu turns on a readout in every 3D viewport: in
Edit Mode it shows the summed world-space length of the selected edges, and
one line per chain when the selection is several chains (``edge_chain`` does
the maths). The switch is a WindowManager property, so it is never saved in
the .blend and starts off in each session. Nothing is added to the scene.
"""

from __future__ import annotations

import bpy

from . import edge_chain


PROP = "blendmax_total_edge_length"

_FONT = 0
_FONT_SIZE = 12.0
_LINE_HEIGHT = 17.0
_MARGIN = 14.0

# The readout is cached so orbiting a big mesh does not re-read every edge on
# each redraw. It is rebuilt after a depsgraph update (an edit, a selection
# change, undo) or when the scene or its units differ from the ones it was
# built with: Units panel changes only send a window redraw and tag no ID, so
# they never reach the depsgraph handler (PR #68 review).
_state = {"handle": None, "dirty": True, "lines": None, "key": None}


def collect_chains(context) -> tuple[edge_chain.EdgeChain, ...]:
    """Chains of the selected edges of every mesh in Edit Mode, world space."""

    import bmesh

    edges = []
    positions = {}
    for obj in getattr(context, "objects_in_mode_unique_data", None) or ():
        if obj.type != "MESH":
            continue
        matrix = obj.matrix_world
        mesh = bmesh.from_edit_mesh(obj.data)
        for edge in mesh.edges:
            if not edge.select:
                continue
            first, second = edge.verts
            # BMesh vertices are unique per mesh, so they key the chains
            # directly: two objects never join, even where they touch.
            for vert in (first, second):
                if vert not in positions:
                    positions[vert] = tuple(matrix @ vert.co)
            edges.append((first, second))
    return edge_chain.chains(edges, positions)


def scene_formatter(scene):
    """Length text in the scene's units (Scene > Units)."""

    units = scene.unit_settings

    def adaptive(value):
        return bpy.utils.units.to_string(
            units.system, "LENGTH", value * units.scale_length, precision=4
        )

    return edge_chain.length_formatter(
        units.system, units.length_unit, units.scale_length, adaptive
    )


def _cache_key(scene) -> tuple:
    """What the cached lines depend on besides the meshes: the scene (two
    windows can show different scenes) and its unit settings."""

    units = scene.unit_settings
    return (scene.as_pointer(), units.system, units.length_unit, units.scale_length)


def readout(context) -> list[str]:
    key = _cache_key(context.scene)
    if _state["dirty"] or _state["lines"] is None or _state["key"] != key:
        _state["lines"] = edge_chain.readout_lines(
            collect_chains(context), scene_formatter(context.scene)
        )
        _state["dirty"] = False
        _state["key"] = key
    return _state["lines"]


def _right_inset(context) -> float:
    """Width of the sidebar when it overlaps the viewport, else 0."""

    if not context.preferences.system.use_region_overlap:
        return 0.0
    for region in context.area.regions:
        if region.type == "UI" and region.width > 1:
            return float(region.width)
    return 0.0


def _draw() -> None:
    context = bpy.context
    if not getattr(context.window_manager, PROP, False):
        return
    if context.mode != "EDIT_MESH":
        return
    import blf

    lines = readout(context)
    scale = context.preferences.system.ui_scale
    blf.size(_FONT, _FONT_SIZE * scale)
    blf.color(_FONT, 1.0, 1.0, 1.0, 1.0)
    blf.enable(_FONT, blf.SHADOW)
    blf.shadow(_FONT, 3, 0.0, 0.0, 0.0, 0.8)
    blf.shadow_offset(_FONT, 1, -1)
    # Bottom right: the 3D viewport keeps that corner free (the last-operation
    # panel sits bottom left, the overlay text top left, the gizmos top right).
    right = context.region.width - _right_inset(context) - _MARGIN * scale
    for row, text in enumerate(reversed(lines)):
        width, _height = blf.dimensions(_FONT, text)
        blf.position(_FONT, right - width, (_MARGIN + row * _LINE_HEIGHT) * scale, 0.0)
        blf.draw(_FONT, text)
    blf.disable(_FONT, blf.SHADOW)


@bpy.app.handlers.persistent
def _mark_dirty(*_args) -> None:
    _state["dirty"] = True


def _redraw_viewports(context) -> None:
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _on_toggle(_self, context) -> None:
    _state["dirty"] = True
    _redraw_viewports(context)


def register() -> None:
    setattr(
        bpy.types.WindowManager,
        PROP,
        bpy.props.BoolProperty(
            name="Total Edge Length",
            description=(
                "Show the total length of the selected edges in the 3D "
                "viewport (Edit Mode), with one line per chain"
            ),
            default=False,
            update=_on_toggle,
        ),
    )
    _state["handle"] = bpy.types.SpaceView3D.draw_handler_add(
        _draw, (), "WINDOW", "POST_PIXEL"
    )
    if _mark_dirty not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_mark_dirty)
    _state["dirty"] = True
    _state["lines"] = None
    _state["key"] = None


def unregister() -> None:
    if _mark_dirty in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_mark_dirty)
    if _state["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_state["handle"], "WINDOW")
        _state["handle"] = None
    if hasattr(bpy.types.WindowManager, PROP):
        delattr(bpy.types.WindowManager, PROP)
    _state["lines"] = None
    _state["key"] = None
