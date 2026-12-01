# BlendMax Changelog

This file records user-visible changes to the 3ds Max exporter/cleanup and the
Blender importer. BlendMax is still alpha software; host-tested baselines are
called out separately from automated coverage.

## Max Exporter 0.1.0-alpha.4.3.1 — Unreleased

### Fixed

- **Install Update** now re-imports `blendmax_install` and the shared archive
  policy, so a second update in the same 3ds Max session runs the installer
  the first update put on disk rather than the copy already loaded.
- If the installed updater itself cannot be loaded, **Install Update** shows
  the normal "BlendMax Update Failed" dialog with reinstall instructions
  instead of a raw Python error.

### Changed

- The release ZIP no longer ships maintainer tooling
  (`tools/github_app.py`, `tools/blender_headless.py` and their tests).

### Release metadata

- Bumps the Max exporter and AppBundle version (`AppVersion` 0.1.0.5) so the
  updater fix is identifiable in installed builds.

### Verification

- Host-checked in 3ds Max 2025: two **Install Update from ZIP** actions in one
  session; the second loaded the installer the first one put on disk.

## Blender Importer 0.1.21 — Unreleased

### Added

- Adds **BlendMax > Curve UV > Project From View**. Each selected Curve gets a
  real `UVMap`, projected from the 3D viewport with the same mapping as
  Blender's **Mesh > UV > Project From View**. A Curve cannot store a UV map
  itself, so a **BlendMax Curve UV** Geometry Nodes modifier on the Curve
  writes it onto the Curve's evaluated geometry. No second object is made, and
  the Curve stays an editable Curve; removing the modifier removes the UVs.
- The view is stored on the modifier, under its closed **Stored View** panel,
  as 16 numbers: Blender does not let a modifier input hold a matrix. All
  Curves share one **BlendMax Curve UV** node group.
- In a perspective view, points on or behind the viewpoint get a finite UV
  instead of an infinite one: the node graph skips the perspective divide
  there, the same way the out-of-view count does, and counts them as outside.
- Editing the Curve's shape afterwards keeps the projection: new points are
  projected through the stored view.
- The menu runs from the top bar, so it projects from the largest 3D viewport
  on the screen. Running the command from inside a viewport with F3 search uses
  that viewport. In camera view it keeps the viewport framing rather than
  switching to the render camera's frame.
- Running it again updates the same modifier from the current view. Other
  modifiers on the Curve are left alone, and a new Curve UV modifier goes last.
- It works in Object Mode only, and asks you to switch from any other mode.
- A Curve without faces, such as an open line with no bevel, is skipped and
  named in the report. Vertices outside the view keep their true position
  beyond 0..1 and are counted in the report.
- Adds **BlendMax > Edge > Total Edge Length**, a checkbox that turns on a
  readout at the bottom right of every 3D viewport. In Edit Mode it shows the
  summed length of the selected edges, however many there are, for example
  `Total edge length: 2673.0 mm (25 edges)`. When the selection is several
  separate chains, a line per chain follows, longest first, marked closed or
  branched where that applies (more than eight chains fold into one line).
- Lengths are in world space, so object scale counts, and use the scene's
  Units panel (length unit and Unit Scale). Edges of different objects never
  join into one chain.
- The readout follows selection changes, edits and undo. It is not saved in
  the .blend and adds nothing to the scene; the switch is off in each new
  session.

## Blender Importer 0.1.20 — Unreleased

### Changed

- Aligns the Blender importer and extension version at **0.1.20** across the
  manifest, Python metadata, build output, documentation, and version tests.
  This is the version used for the current Blender host validation.
- Adds a cached **Restart Blender** notice in Add-on Preferences when the
  version loaded in this Blender process differs from the version currently in
  `blender_manifest.toml`. The notice is driven by a small persisted state
  record (`blendmax/blendmax_restart_state.json` under Blender's user config
  directory) that is set when the versions diverge and consumed once the
  updated code is running; it does not depend on an extension-update callback
  or an updater.
- Adds a one-shot **Restart Blender** dialog when the update is detected. It
  follows BlenderKit's success-popup pattern: a floating dialog with
  **Restart Blender** and **Later** actions that appears without opening
  Preferences, invoked from a one-shot scene update rather than a timer.
  It is offered once per update event (recorded in the same state file), is
  skipped in background sessions, and never replaces the preferences notice.
- Keeps the loaded version in Blender's process-local driver namespace so
  disabling and re-enabling the add-on does not hide a pending notice. After
  Blender restarts, the currently installed version becomes the new baseline.
  Manifest reads happen in a timer, not during UI drawing.
- Changes that do not bump the manifest `version` do not trigger the notice;
  development builds must bump it when a change needs a restart notice.

### Added

- Adds **BlendMax > Presentation > Create Measurement Cage**, a renderable
  world-axis lattice generated from the shared presentation bounds for one or
  more selected objects and their descendants. Each dimension is rounded up to
  a configurable envelope increment from the combined bounds' minimum corner.
  The default grid targets 1 m cells using those standardized envelope
  dimensions; per-axis division overrides, and in-front visibility (disabled
  by default) are configurable from the operator. When every selected object
  shares one dedicated collection, the presentation collection nests inside
  that collection; loose objects keep it at the scene root. The cage contains
  only the physical lattice, with no dimension text. It uses beveled curves and a
  dedicated bright-red material so it is visible in the viewport and in
  renders. Re-running the command updates the
  existing BlendMax presentation cage instead of accumulating duplicates. A
  companion
  **BlendMax > Presentation > Remove Measurement Cage** command removes the
  cage and its supporting datablocks. The top-level **BlendMax** menu is
  registered in Blender's application menu row beside **File**, **Edit**,
  **Render**, **Window**, and **Help**.

### Fixed

- A failed import now also removes the curves, armatures, cameras, lights and
  actions it created, instead of leaving them in the file as orphan data.
- The **Restart Blender** button in the update notice and dialog now really
  restarts Blender: it launches a new Blender, reopening the saved file, and
  then quits the old one. With unsaved changes it first asks **Save &
  Restart** or **Discard & Restart**. Images with unsaved edits, which saving
  the .blend does not write, are listed in the dialog as a warning before
  they would be lost. Auto-saved preferences with pending changes are written
  before the new Blender starts, so it never reads an older copy. If the new
  Blender cannot be started, the current session keeps running and reports an
  error.
- Fixed a regression where every face on an imported mesh with a manifest
  material assignment silently collapsed onto material slot 0, discarding
  the per-face material assignment 3ds Max exported and Blender's FBX
  importer had correctly read back. The importer previously called
  `Mesh.materials.clear()` before rebuilding a mesh's converted material
  slots; clearing the slot collection resets every polygon's
  `material_index` to 0 as a side effect. The rebuilt slot list was always
  correct, but every face pointed at slot 0 regardless of which material it
  had actually been assigned to in 3ds Max. Confirmed against a Multi/Sub-
  Object chair asset: Blender's native FBX import read `0:70, 1:408, 2:888,
  3:758, 4:2098, 5:8404` across 12,626 faces; the old BlendMax rebuild
  collapsed that to `0:12626`. Meshes are now rebuilt by replacing slot
  contents in place instead, which never touches `polygon.material_index`.
  Meshes with no manifest assignment keep the previous behavior (their raw
  FBX materials are still cleared and dropped).
- Added a warning, surfaced through the existing import warnings list, when
  a manifest/material-graph mismatch means fewer materials are being
  assigned than the mesh's imported slot count. Those faces are remapped
  by Blender onto the mesh's last remaining slot rather than left correctly
  assigned, so this is now visible in the import summary instead of silent.
- Prevented FBX-native material names from colliding with manifest-authored
  material names and receiving Blender's automatic `.001` suffix. Freshly
  imported FBX materials are temporarily renamed before manifest materials
  are created, freeing the original names while preserving identity-based
  cleanup of the native FBX material datablocks.
- Rejects manifests whose internal cross-references do not resolve. A manifest
  could previously name a parent object, a material assignment target, a
  `material_ref`, a `sub_materials`/`sub_textures` graph link, or a texture's
  `graph_node_id` that did not exist, and the import continued with a warning
  while silently dropping the affected parenting, material, or texture binding.
  These are now reported as a manifest validation error naming the offending
  field, index, and reference value, so a malformed package fails with a
  precise message instead of importing partially. Only `null` means "no
  parent", "no material", or "no graph node": a present-but-falsy value
  such as `0` or `""` is still a reference and is reported rather than
  silently absorbed, including for a texture's `graph_node_id`. A parent
  cycle is reported as a manifest error rather than a bare `ValueError` from
  the placement pass.
- Rejects manifests that assign more than one material to the same object,
  including exact duplicates, naming the object id and both offending entry
  indices. Duplicate assignments previously imported with a silent
  last-assignment-wins outcome; normal exporter output cannot contain them
  (node ids are unique by construction), so this only affects hand-authored
  or third-party manifests.
- Rejects `.blendmax` packages whose member layout collides: a file member
  whose path another entry needs as a directory (`a` plus `a/b`), including an
  unimported member that shadows a declared texture's folder. This previously
  surfaced mid-import as a raw filesystem error after part of the package had
  already been extracted, or, for the shadowing shape, was accepted outright.
  The layout check runs over the whole archive before anything is written,
  like the duplicate rejection above, and the actual decompressed bytes are
  also bounded while reading, as defence in depth behind the declared-size
  check. Normal exporter output cannot produce either shape.

## Blender Importer 0.1.8 — 2026-09-08

### Added

- Makes the **[BlendMax]** controller itself the visible asset-bounds display:
  a selectable CUBE Empty whose XYZ scale encodes the exact imported asset
  bounds, applied after hierarchy reconstruction while preserving imported
  world transforms.
- Promotes exactly one eligible parentless imported group head as the asset
  controller; otherwise a synthetic controller is created.
- Stores controller provenance, including `blendmax_original_*`, plus
  `blendmax_controller` and `blendmax_controller_source` metadata.

### Changed

- The promoted/synthetic controller is positioned at the computed bounds center
  with identity rotation and shown as a selectable CUBE Empty; its XYZ scale
  encodes the imported bounds and is applied after hierarchy reconstruction while
  imported world transforms are restored. Recommended scale is applied uniformly
  on top of the controller scale.
- Hierarchy restoration uses preserve-world parenting with explicit dependency-graph
  flushes, so imported hierarchy transforms are not distorted during adoption.
- Degenerate bounds use a tiny epsilon on zero-extent controller axes to keep the
  controller matrix invertible while remaining visually flat on the affected axis.

### Release metadata

- Bumps the Blender importer and extension manifest version to **0.1.8**.

### Verification

- Real Blender extension installation behavior remains a host-level gate
  because the ordinary Python CI suite does not import `bpy`.

## Blender Importer 0.1.7 — 2026-09-04

### Added

- Adds a structured **BlendMax Import Complete** popup after successful imports.
- Shows object, material, packaged-texture, warning, and compatibility-note counts in one place.
- Separates actionable warnings from known compatibility notes while retaining the detailed console output for debugging.
- Shows an explicit clean-import confirmation when no warnings or notes were generated.

### Release metadata

- Bumps the Blender importer and extension manifest version to **0.1.7**.

### Verification

- Added bpy-free coverage for the UI-neutral summary payload.
- Existing importer diagnostics and console reporting remain unchanged.

## Blender Importer 0.1.6 — 2026-09-04

### Added

- Adds a compact **⚠ Restart Blender** notice in BlendMax Add-on Preferences
  when a one-restart refresh is pending. *(Replaced in 0.1.12 by a notice based
  on the running-versus-installed manifest version.)*

### Release metadata

- Bumps the Blender importer and extension manifest version to **0.1.6**.

### Verification

- Clean Blender 5.2 runtime re-import passed with one genuine missing-texture warning, one grouped unsupported-parameter note, one grouped glossiness note, and no per-field VRayMtl warning spam.
- Refraction/reflection diagnostics honor `brdf_useRoughness`: equal values in
  roughness mode stay silent, while divergent values remain grouped as an
  approximation note.

## Max Exporter 0.1.0-alpha.4.3.0 — 2026-09-03

### Changed

- Adds alpha/opacity protection to the cleanup workflow so affected source geometry can be skipped instead of being joined.
- Adds recursive Standard, Physical Material Cutout, and V-Ray opacity-map detection with conservative failure handling.
- Adds cleanup-entrypoint regression coverage for Skip/Merge/Cancel boundaries and mixed protected/unprotected scenes.
- Detects Physical Material Cutout from the exposed `cutout_map` / `cutout_map_on` slots without relying on a renderer class-name spelling.

### Release metadata

- Bumps the Max exporter and AppBundle version so the alpha/opacity cleanup protection change is identifiable in installed builds.

## Max Exporter 0.1.0-alpha.4.2.0 — 2026-09-02

### Changed

- Raises the grouped-asset export payload limit from **30 to 500 geometry nodes**.
- Boundary coverage accepts 500 objects and rejects 501.

### Release metadata

- Bumps the Max exporter and AppBundle version so the limit change is identifiable in installed builds.

## Blender Importer 0.1.5 — 2026-09-02

### Added

- Resolves manifest parameter names case-insensitively while preserving their
  exact spelling, so casing variations can no longer silently fall back to
  default values and distinct property names cannot collapse into one another.
  Known cross-release spellings can be registered in an explicit alias table
  instead of relying on implicit punctuation stripping.
- Maps V-Ray `VRayMtl` anisotropy, sheen, and thin film to native Principled
  BSDF inputs. Anisotropy magnitude becomes Blender's Anisotropic input, with a
  quarter turn added for negative V-Ray values and the 0..1 rotation passed
  through as Blender's 0..1 full-circle Anisotropic Rotation. Sheen color's
  luminance drives Sheen Weight and the original color maps to Sheen Tint;
  sheen glossiness is inverted to Sheen Roughness. Thin-film IOR maps directly,
  and thickness uses the minimum value when no thickness-blend map is active.
- Maps V-Ray coat color to Coat Tint, `diffuse_roughness` to Diffuse Roughness,
  and thin-walled refraction to Blender's Thin Wall flag.
- Adds an importer/exporter parameter-name contract test covering every literal
  VRayMtl parameter lookup and the exporter's `VRAY_MTL_PROPERTIES` whitelist.
- Adds the `ImportSummary.notes` channel so known limitations can be reported as
  informational notes instead of warnings.

### Diagnostics

- Known V-Ray properties that are intentionally preserved but do not yet have a
  direct Principled BSDF mapping are grouped into one note rather than emitted
  as individual warnings. The note uses the format:

  > `(field/field/field/...) is not supported yet, wait for future BlendMax updates`

- The currently known unsupported group includes V-Ray anisotropy-axis
  metadata, `brdf_type`, coat darkening, material-option flags, reflection and
  refraction depth/fog/dispersion controls, self-illumination GI controls, and
  translucency controls. Their original values remain in the stored manifest
  for future BlendMax support.
- Truly unexpected/unrecognized VRayMtl parameters remain warnings using the
  existing `has no Blender mapping yet` diagnostic. This keeps future exporter
  additions visible without flooding normal imports with expected limitations.
- Materials with separate reflection and refraction glossiness values are
  reported once as a grouped note using the affected material names.
- Missing packaged texture data remains a genuine warning.

### Host evidence

The requested real-host validation for the new VRayMtl parameter handling is complete.

## Blender Importer 0.1.4 — 2026-08-26

### Fixed

- Removes synthetic or otherwise undeclared objects created by Blender's FBX
  importer instead of retaining them inside the imported asset.
- Removes the discarded object's orphaned mesh/curve data where applicable.

### Host evidence

- Importer 0.1.3 eliminated all 27 unsupported-PhysicalMaterial warnings from
  the Ring-Light package and reconstructed 26 materials.
- That pass exposed one undeclared `Untitled` FBX object; the 0.1.4 correction
  removed the object and its large cube during the Blender 5.2 retest.
- Ring-Light completed with 26 objects, 26 materials, no warnings or errors,
  visible packaged textures, and intact hierarchy/world-origin placement.
- All 99 automated project tests pass.

## Blender Importer 0.1.3 — 2026-08-26

### Added

- Translates 3ds Max `PhysicalMaterial` graphs to native Principled BSDF
  shaders instead of magenta fallbacks.
- Maps base color/weight, reflectivity, roughness and its invert state,
  metalness, transparency, IOR, thin-wall state, emission, coat, sheen,
  anisotropy, SSS weight, thin film, bump, and cutout values.
- Resolves exported Physical Material map-enable controls and wires supported
  base-color, weight, reflectivity, roughness, metalness, transparency,
  emission, coat, bump, and cutout maps.

### Automated validation

- Parsed the production Ring-Light package: 26 Physical Materials and two
  packaged Bitmaptexture base-color links enter the native translation path
  without fallback warnings.
- All 97 automated project tests pass. Blender 5.2 host validation remains
  pending.

## Max Exporter 0.1.0-alpha.4.1.0 — 2026-08-25

### Added

- Detects separate cleanup materials that share a normalized name.
- Builds conservative SHA-256 fingerprints from material class, readable
  parameters, sub-material slots, texture-map slots, and recursive graph
  structure.
- Captures every readable Physical Material value. V-Ray comparison includes
  conversion-relevant parameters, map controls, and the same recursive graph.
- Offers a confirmation for each structurally identical same-name set.
- Creates one copied `<name>_MERGED` material for an approved set and resolves
  its faces to one output material mesh.
- Keeps same-name materials with different classes, values, or nested maps
  separate. Refusing a merge also preserves the original material identities.

### Verified

- 3ds Max 2025.3 ring-light host pass: 74 input meshes became 26 output meshes.
- Five identical material sets were merged, replacing ten original material
  assignments.
- 141 imported Shape/segment objects were deleted through the existing safety
  confirmation.
- All 92 automated project tests pass.

## Max Exporter 0.1.0-alpha.4.0.1 — 2026-08-25

### Fixed

- Requires one opened root-group head selected through its pink group box.
- Replaced the ambiguous root-selection error with explicit pink-box guidance.
- Detects Shape/Spline/Line descendants and zero-polygon imported linework.
- Added the separate Shape deletion confirmation and refusal error.
- Purges stale `blendmax_max` modules before menu actions so installed Python
  updates do not continue executing an older in-memory core.
- Bumped both the friendly and Autodesk AppBundle versions so downloaded and
  installed builds can be distinguished reliably.

### Verified

- Ring-light host pass: 74 input meshes became 31 material meshes before
  duplicate-material merging was added.
- 141 imported Shape/segment objects were detected and deleted while retaining
  the root.

## Max Exporter 0.1.0-alpha.4.0 — 2026-08-25

### Added

- Added **Cleanup > Join Mesh by Material...** for hierarchy-heavy SketchUp
  assets.
- Splits Multi/Sub faces through explicit `materialIDList` values and joins by
  actual material identity rather than display name.
- Builds replacement geometry on copies before deleting source nodes.
- Removes nested groups while retaining the selected root in one undoable
  operation.
- Stops export and cleanup when any scene object is hidden or frozen.

## Blender Importer 0.1.2 — 2026-08-25

### Added

- Installable Blender extension with **File > Import > BlendMax Asset**.
- Safe `.blendmax` validation and selective archive extraction.
- One-pass FBX import followed by indexed manifest/hierarchy reconstruction.
- World-origin placement that centers the footprint, grounds the asset at Z=0,
  and avoids applying the same translation twice to nested children.
- Multi/Sub material-slot reconstruction and Principled BSDF conversion for the
  current `VRayMtl` feature set.
- Recursive handling for `VRay2SidedMtl`, `Bitmaptexture`, `VRayBitmap`,
  `Normal_Bump`, `VRayColor`, and basic `Noise`.
- Packed images, stored source manifest, magenta unsupported-shader fallback,
  and cleanup of failed import attempts.
- Deterministic extension ZIP builder targeting Blender 4.2 or newer with no
  declared maximum version.

### Verified

- Basketball: mesh, two material slots, diffuse/normal wiring, and grounded
  world-origin placement passed in Blender 5.2.
- Four potted plants: 12 meshes, hierarchy, Multi/Sub, `VRay2SidedMtl`,
  packed images, procedural bump, reconstructed pivots, and world-origin
  placement passed in Blender 5.2.

## Max Exporter 0.1.0-alpha.3.6 — 2026-08-20

- Raised the grouped-asset limit from 15 to 30 geometry nodes.
- Retained the 31-object rejection boundary.
- Verified the limit against the four-potted-plants production asset.

## Max Exporter 0.1.0-alpha.3.5 — 2026-08-19

- Replaced conservative rotated-node bounds with evaluated world-space mesh
  bounds and retained a safe node-bound fallback.
- Deletes temporary mesh snapshots immediately after measurement.

## Max Exporter 0.1.0-alpha.3.4 — 2026-08-19

- Temporarily opens closed groups for isolated FBX selection and restores their
  original open/closed state afterward.
- Rejects unexpected Max selection expansion before FBX export.

## Max Exporter 0.1.0-alpha.3.3 — 2026-08-18

- Preserved Reflection Roughness/Glossiness map controls.
- Limited texture packaging to graph-reachable maps.
- Added explicit graph-node/property ownership for packaged textures.
- Restored FBX exporter settings after success and failure.
- Formalized the geometry-only v0.1 contract and manifest schema 0.1.1.

## Max Exporter 0.1.0-alpha.3.2 — 2026-08-18

- Fixed installed menu launchers under `python.ExecuteFile`.
- Established the persistent menu/export baseline used by subsequent tests.

## Max Exporter 0.1.0-alpha.3.1 — 2026-08-18

- Corrected 3ds Max 2025 AppBundle component categories and menu registration.

## Max Exporter 0.1.0-alpha.3 — 2026-08-18

- Preserved separate Fresnel and refraction IOR values and the IOR-lock state.
- Expanded the verified core `VRayMtl` material feature set.

## Max Exporter 0.1.0-alpha.2 — 2026-08-14

- Published the initial Python-first 3ds Max exporter and `.blendmax` package.
- Added compatibility handling for 3ds Max 2025.3 and V-Ray 7.00.x–7.40.x.
