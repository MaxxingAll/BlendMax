# BlendMax Blender Importer 0.1.21 Test Matrix


## Material-name collision reservation (`.001`) — PENDING HOST TEST

**Purpose:** Verify that an FBX-native material name identical to a manifest
material name does not cause the BlendMax-authored material to receive a
Blender collision suffix such as `.001`.

**Repro asset:** An FBX whose mesh includes a material named exactly
`Wood Veneer 01`, paired with a `.blendmax` manifest assignment that builds a
material with the same exact name. The mesh should also have at least two
distinct per-face material assignments so material-index preservation can be
checked independently.

**Procedure:**

1. Import the prepared `.blendmax` package through the normal BlendMax importer.
2. In the Outliner / Material Properties, locate the final `Wood Veneer 01`
   material.
3. Confirm the manifest-driven material is named exactly `Wood Veneer 01` and
   no unexpected `Wood Veneer 01.001` material was created by the collision.
4. Confirm the mesh material slots reference the converted BlendMax materials.
5. Compare the native FBX polygon `material_index` sequence with the values
   after BlendMax slot rebuilding; each face must resolve to the same logical
   material as the native import.
6. Confirm temporary FBX-native materials are not left attached unexpectedly.

**Expected:** Exact manifest material name is preserved; no `.001` suffix is
introduced by the FBX/manifest name collision; material-slot ordering and
per-face assignments remain intact.

**Evidence:** Record Blender version, BlendMax build, repro package, final
material names, final slot order, native/post-import material-index sequences,
and a screenshot of the final material list.

**Automation boundary:** The Python regression tests model Blender's
collision-renaming behavior but do not execute Blender or `bpy`; this matrix
entry is the real-host validation gate.


## Scope

Primary tested target: Blender 5.2. Minimum declared version: Blender 4.2.0. No
maximum Blender version is declared; API variation is contained in the Blender
adapter through operator, socket, and property feature detection.

The importer does not run a background service or persistent handler. A
lightweight timer checks the installed manifest version every five seconds;
when a change is detected, a one-shot scene-update handler (removed as soon
as it runs or when the add-on is disabled) invokes the restart dialog.
Preferences draw only the cached version-mismatch state. BlendMax has no
in-process reload control or updater callback integration.

## Automated status

GitHub Actions runs the ordinary Python test suite on Python 3.11, 3.12, and
3.13. The suite covers Blender packaging/manifest behavior, importer
translation, V-Ray parameter and map contracts, diagnostics grouping, Max
cleanup/export validation, installer / update paths, and extension registration
plus restart-notice state handling. The exact suite count is intentionally
taken from the latest CI run rather than maintained as a static number here.

The headless V-Ray fixtures are deliberately simulated manifests, not claims
that a running V-Ray host produced those exact values. They provide a fast
regression layer for the importer pipeline; real Max/V-Ray A/B tests remain the
ground truth for renderer-specific host behavior.

## Version metadata

- Extension version: **0.1.21** — declared in `blender_manifest.toml`, which is
  the metadata Blender reads for an installed extension and the value the build
  uses to name the artifact (`blendmax_importer-0.1.21.zip`).
- `blender_version_min`: **4.2.0**.
- `__init__.py` mirrors the version in `__version__` and in the legacy `bl_info`
  dict. Nothing in the repository reads those two, so
  `tests/test_blender_extension_build.py` (`BlenderVersionMetadataTests`) pins
  all three against each other and fails if any one moves alone.
- A fourth value is a hand-maintained expectation rather than a declaration: the
  literal `"0.1.21"` asserted by `BlenderExtensionBuildTests` in the same file. It
  must move with the other three, or that test fails with no other explanation.

## Archive validation coverage

The `.blendmax` validator (`blendmax_blender/package.py`) runs before any
extraction: a rejected package yields no contents and no member is written.

**Windows path components** — `_safe_name` / `_windows_hazard`, covered by
`ArchiveFilenameHardeningTests` and `ArchiveSecurityRegressionTests` in
`tests/test_blender_package.py`:

- Windows reserved device names are rejected case-insensitively and regardless
  of extension: `CON`, `PRN`, `AUX`, `NUL`, `CONIN$`, `CONOUT$`, `COM1`–`COM9`,
  `LPT1`–`LPT9`, plus the ISO/IEC 8859-1 superscript forms `COM¹`–`COM³` and
  `LPT¹`–`LPT³` — 30 names.
- A component with a trailing `.` or a trailing space is rejected, because
  Windows strips those and two members would collapse onto one file.
- A colon in any component is rejected (NTFS alternate data stream, or a
  drive-relative path).
- **Every** component is checked, not only the basename, so `dir/CON/file.txt`
  and `a/b:c` are refused as well.
- Boundaries deliberately left valid, and tested: `COM0`, `LPT0`, `COM10`,
  `LPT10`, `CLOCK$`, the Unicode superscripts block (`COM⁴`), names that only
  resemble hazards (`CONSOLE.txt`, `conartist.txt`), and superscripts in
  ordinary names (`x².txt`).

**Traversal, symlinks and duplicates:**

- absolute paths, `..` in any component, and mixed-separator traversal such as
  `a/..\..\file` are rejected;
- symlink members (`S_IFLNK` set in `external_attr`) are rejected;
- duplicate archive paths are rejected case-insensitively, including a nested
  collision such as `Textures/wood.png` against `textures/wood.png`;
- a file member whose path another entry needs as a directory (`a` plus `a/b`)
  is rejected by a whole-archive layout scan, like the duplicate check --
  including an unimported member that shadows a declared texture's directory
  (`extra` plus a declared `extra/x.png`).

**Resource limits** — `_validated_members`: at most `2048` entries and `16 GiB`
of declared uncompressed size, evaluated from `ZipInfo.file_size` before
extraction begins, plus the whole-archive layout check above. `open_blendmax`
additionally bounds the bytes actually decompressed while reading (manifest and
extracted members, cumulatively), refusing any chunk that would cross the same
limit -- belt-and-braces, since CPython's reader already enforces the declared
size. Entry-count boundaries are exercised at the real limit; byte boundaries
patch the limit down, because a real 16 GiB fixture is not built.

**Manifest referential integrity** — `tests/test_blender_manifest.py`: dangling
`parent_id`, assignment `object_id` / `material_ref`, `sub_materials[*].ref`,
`sub_textures[*].ref` and `texture.graph_node_id` references are reported as
manifest errors naming the field and value, and a parent cycle is reported as a
manifest error rather than a bare `ValueError`.

**Update ZIP path** — `blendmax_install._safe_extract`, covered by
`tests/test_installer.py` (`UpdateZipResourceLimitTests`,
`UpdateZipSecurityRegressionTests`): the same entry-count, byte and layout
limits, the Windows filename rules (the gap once tracked as #39), plus
absolute-path, symlink and traversal rejection, and preflight refusals that
leave an already-populated destination untouched. The decompressed-byte
refusal can stop a member mid-write; the extraction target is a throwaway
staging directory on this path.

**Automation boundary:** everything above is ordinary Python over `zipfile`, so
it is unit-tested without `bpy`. None of it is host-verified inside Blender.

## Blender extension update — PENDING HOST TEST

1. Install version N-1 and start Blender.
2. Confirm the restart notice is absent.
3. Update to N through Blender's native Extensions UI without restarting.
4. Wait about five seconds and confirm the red **Restart Blender** action
   appears in Preferences with both the running and installed versions. The
   one-shot restart dialog with **Restart Blender** and **Later** actions
   appears on Blender's next scene update after the change is detected (for
   example, after an edit in the viewport).
5. Restart Blender and confirm the notice disappears and the importer works.
6. Repeat the update through **Install from Disk**.
7. After updating without restarting, disable and re-enable BlendMax; confirm
   the notice remains until Blender restarts and the dialog does not appear
   again for the same update event.

Changes that do not bump `version` in `blender_manifest.toml` cannot trigger the
notice. Development builds must bump the manifest version when needed.

Record the exact Blender version, build ZIP, and result here after host
validation. The automated suite cannot verify extension-loader behavior because
it does not import `bpy`.

## Curve UV > Project From View

The UVs live on the Curve itself: a **BlendMax Curve UV** Geometry Nodes
modifier writes `UVMap` from a view stored on the modifier. No other object is
made.

**Host-checked in Blender 5.2.3** (background, real `bpy`, the repo module):

- The modifier's `UVMap` matches `curve_uv.project_from_view` to within 4e-08
  on a 1200 x 700 perspective view, on a filled flat Curve and an extruded one.
  An open Curve without faces is skipped and gets no modifier.
- A re-run from a 600 x 900 view at another angle updates the same modifier
  (still one modifier, one node group) and matches to 6e-08.
- Moving a control point afterwards keeps the match (5e-08): new points go
  through the stored view.
- At and behind the viewpoint (PR #67 review), the node graph's real output on
  a mesh with w = 0, 1e-7 and -2 equals the reference exactly to 6 places and is
  finite; at w = 2e-5 (just in front, UV about 12500) it differs only at float32
  precision. An extruded Curve crossing the eye plane, run through the tool,
  gets finite UVs within 1.5e-07 of the reference, 58 of 96 points counted
  outside.
- Save and reload keep the Curve a Curve, the modifier and the same UVs.
- Cycles with an Image Texture that has no UV input uses the stored `UVMap`: a
  2 x 2 test image renders upright, as the view saw it.
- The derived-mesh build this replaces matched Blender's own
  `uv.project_from_view` to 6e-08 through the same `project_from_view`; camera
  view keeps the viewport framing rather than the render camera's frame.

**Live pass in Blender 5.2.3:** the built ZIP installed with `extension
install-file` into a throwaway profile, driven by real mouse and keyboard input,
on a three-curve SVG logo:

- **BlendMax > Curve UV > Project From View** opens and runs from the top bar:
  "Curve UV: 3 curve(s) projected.", three Curves, one shared node group, no new
  objects. The SVG importer's own flat `UVMap` is replaced, not duplicated. A
  colour grid runs continuously across all three Curves (zoomed check).
- Orbiting afterwards keeps the texture on the Curves. F3 search from the
  viewport re-projects from the new view.
- Found live and fixed: after that re-run, Material Preview kept drawing the old
  UVs although the Curves held the new ones; an object or data update tag did
  not help, a Solid/Material Preview switch did. The tool now flips the
  modifier's viewport switch and sets it back, and the re-run redraws at once.
- Ctrl+Z restores the previous projection.
- Running in Edit Mode gives "Switch to Object Mode first." and changes nothing.
- Scaling a Curve by 1.3 in Edit Mode and leaving Edit Mode keeps the texture
  fixed in space with no re-run (UV span 0.13 to 0.17).
- The modifier panel shows the shared group and a closed **Stored View** panel.
- Deleting Curves with X or Delete drops the node group's users (3, 2, 1) and
  leaves nothing of the tool behind.
- With only the Camera selected: "Select one or more Curve objects first."

**V-Ray for Blender 7.40.03, Blender 5.2.3** (the maintainer's profile, the repo
module loaded by script, nothing installed): a filled Curve projected by the
tool, with a V-Ray Light Mtl whose V-Ray Bitmap keeps its default Mapping,
renders a four-colour test image upright. With the stored view turned 90
degrees the quadrants turn with it, so V-Ray reads the modifier's `UVMap` and
not a bounding-box fallback.

**PENDING:** Blender 4.2, the minimum version (its modifier inputs are ID
properties, covered only by a unit test).

## Edge > Total Edge Length

A viewport readout of the selected edges' summed length, switched by a
WindowManager property (never saved). Maths in `edge_chain.py`, Blender glue in
`blender_edge_chain.py`.

**Live pass in Blender 5.3.0** (2026-12-01): the built ZIP unzipped into a
throwaway profile (`extension install-file` hung on this PC) and enabled by the
probe; everything below driven by real mouse and keyboard. Scene units
Millimetres. Objects: `PageFace`, the Storybook page face (24 pieces of
16.375 mm on R450, then 2280 mm), and `Loop`, a 0.4 m square with object scale 2.

- **BlendMax > Edge** shows **Total Edge Length** as an unticked checkbox; a
  click turns it on and the menu then shows it ticked. A second click turns it
  off and the readout disappears at once.
- Both objects in Edit Mode, all selected: `Total edge length: 5873.0 mm (29
  edges)`, `Chain 1: 3200.0 mm (4 edges, closed)` (object scale counted),
  `Chain 2: 2673.0 mm (25 edges)`, bottom right of the viewport.
- Alt+A: `no edges selected`. Edge mode, one click on the flat edge: `2280.0 mm
  (1 edge)`. Ctrl+L: `2673.0 mm (25 edges)`. S 2 Enter: `5346.0 mm`. Ctrl+Z:
  `2673.0 mm` again. Each change shows at once, so selection changes, edits
  and undo all reach the depsgraph handler that refreshes the cached readout.
- Object Mode hides it; back in Edit Mode it returns.
- With the N sidebar open (region overlap on), the readout moves left of it,
  as Blender's own navigation gizmos do.
- No errors in Blender's log.
- PR #68 review fix, same set-up: with the readout on, Scene > Units > Length
  Millimeters -> Centimeters by mouse gives `587.30 cm`, `320.00 cm (closed)`,
  `267.30 cm` at once while the depsgraph flag stayed clean (`dirty` False):
  Units changes reach no depsgraph handler, so the rebuild comes from the
  cache key (scene + unit settings) alone. Before the fix the mm lines stayed.

**Not tested live:** a second 3D viewport, two windows on different scenes
(unit test only), opening another .blend while it is on, Imperial or Adaptive
units (unit tests only), a very large mesh (the
readout is cached and re-read only after a depsgraph update), Blender 4.2.

## Verified Blender 5.2 manual passes

### A. Basketball

1. Install the importer ZIP from disk.
2. Import `Basketbalv2l.blendmax`.
3. Confirm one mesh appears in its own collection under a `[BlendMax]`
   controller.
4. Confirm the mesh has two material slots and retains its polygon material
   split.
5. Confirm the diffuse image uses sRGB, the normal image uses Non-Color, and
   both images are packed.
6. Confirm the normal image flows through a **Normal Map** node rather than a
   height **Bump** node.

### B. Four potted plants

1. Import `4pottedplants.blendmax` into a clean scene.
2. Confirm 12 meshes, the recorded nested group hierarchy, and one asset
   controller are present.
3. Confirm the controller is centered on the asset's world-space bounds center
   and its CUBE display exactly encompasses the imported mesh bounds, the
   plant footprint is centered around X/Y=0, its base rests at Z=0, and
   nested group pivots stay near their own geometry.
4. Confirm the Multi/Sub material retains six leaf/branch slots on its assigned
   meshes.
5. Confirm each leaf `VRay2SidedMtl` becomes a Backfacing-driven front/back
   shader mix.
6. Confirm repeated package images are reused per color-space role and packed.
7. Confirm the procedural pot bump receives a Blender Noise Texture fallback.

### C. Ring-Light Physical Materials

1. Install the importer ZIP and import `RingLight.blendmax` into a clean scene.
2. Confirm the completion message reports 26 objects and 26 materials without
   the previous 27 unsupported-PhysicalMaterial warnings.
3. Confirm none of the materials use the magenta fallback shader.
4. Confirm the `*` and `[Metal Corrugated Shiny]1` materials load, wire, and
   pack their Base Color Map images in sRGB.
5. Confirm materials exported with `roughness=0` and `roughness_inv=true`
   receive Principled Roughness 1.0.
6. Confirm `vidro` receives Transmission Weight 0.8, IOR 1.52, and Thin Wall
   enabled.
7. Confirm the undeclared `Untitled` FBX object and its large cube are absent.

Result: passed in Blender 5.2. All 26 objects and 26 native materials imported
without warnings or errors; the two mapped materials displayed their packaged
images, the hierarchy and world-origin placement remained intact, and the
undeclared `Untitled` cube was absent.

## Verified V-Ray host parameter adaptation

The requested real 3ds Max/V-Ray + Blender checks are complete. The milestone
acceptance criterion is correct BSDF parameter adaptation; renderer-specific
visual parity is not required for these three checks.

### 1. Negative V-Ray anisotropy → +0.25 rotation — PASS

A real `VRayMtl` with `anisotropy = -0.5` and
`anisotropy_rotation = 0.0` imported to Blender with:

- **Anisotropic = 0.5**
- **Anisotropic Rotation = 0.25**

### 2. Sheen Weight = luminance of `sheen_color` — PASS

Real host checks produced:

- white sheen → Weight `1.000`, white tint
- saturated red sheen → Weight `0.213`, red tint
- green `(0, 0.297, 0)` → Weight `0.212`, green tint

### 3. Live Max parameter casing — PASS

Live `getPropNames` confirmed these actual keys and readable values:

- `#reflection_glossiness`
- `#refraction_glossiness`
- `#brdf_useRoughness`
- `#selfIllumination`

## Pass criteria

- Import completes without a Python traceback.
- The notice appears only while running and installed manifest versions differ,
  and clears after Blender restarts.
- The restart dialog appears once per update event and does not appear again
  for the same update after it is dismissed.
- UI drawing uses cached version state and performs no file I/O.
- Relative object transforms, hierarchy, UVs, normals, tangents, and material
  indices visually match the FBX/export manifest after world-origin placement.
- No unpacked image points at the importer's temporary directory.
- The original manifest is present in Blender's Text data and referenced by the
  asset controller.
- Warnings identify real problems; expected unsupported/approximate V-Ray
  behavior is grouped into informational notes.
- Undo removes the imported asset as one operator action.
