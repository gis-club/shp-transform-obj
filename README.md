# shp2model

[中文](README-zh.md) · [Architecture and implementation specification](docs/README.md)

`shp2model` is a CRS-aware, testable pipeline that converts polygonal Shapefiles into validated 3D building models. A single conversion produces OBJ/MTL, GLB, reproducibility metadata, mesh diagnostics, source-feature structure mappings, and a deployable two-scene website.

This repository replaces the former script chain completely. It does not use Delaunay roof edges as walls, does not approximate projected coordinates as longitude/latitude, and does not depend on the bundled Windows-only Aspose wheel.

## What is delivered

For an output directory such as `dist/building`, a successful conversion creates:

```text
dist/building/
├─ model.obj
├─ model.mtl
├─ model.glb
├─ model.manifest.json
├─ model.structure.json
├─ report.json
└─ site/
   ├─ index.html
   ├─ assets/
   │  ├─ model.glb
   │  ├─ model.manifest.json
   │  ├─ model.structure.json
   │  └─ report.json
   ├─ viewer/index.html
   └─ cesium/index.html
```

- OBJ uses local East-North-Up coordinates with Z up.
- GLB uses the glTF right-handed `(east, up, south)` convention.
- `model.manifest.json` records the source CRS, WGS84 anchor, axes, bounds, assets, and statistics.
- `model.structure.json` maps named GLB primitives and triangle ranges to source feature, polygon part, and `roof/wall/hole-wall/base` surface type.
- `report.json` records options, dependency/runtime versions, repairs, skips, diagnostics, stage timings, and mesh-quality gates.
- `/viewer/` is the project model inspector; `/cesium/` validates the same GLB in a geographic scene.

## Geometry guarantees

The geometry core supports Polygon and MultiPolygon, concave rings, multiple holes, mixed winding, repeated closure points, short duplicate edges, and controlled invalid-geometry repair. Mapbox Earcut receives explicit ring-end offsets. Every triangulation is checked for valid indices, positive triangle area, polygon coverage, total area, and overlap.

Extrusion follows these invariants:

- roof triangles face up and base triangles use reversed winding;
- walls are generated only from exterior and interior boundary rings;
- every boundary edge generates exactly two wall triangles;
- hole walls face into the opening;
- OBJ and GLB share the same topology and indices;
- closed output must be watertight, winding-consistent, finite, non-degenerate, free of duplicate faces, and have positive signed volume.

## Coordinate model

The source CRS comes from `.prj` or an explicit `--source-crs`. Geometry is transformed with PyProj into a local Azimuthal Equidistant metric frame centered at a public WGS84 anchor. Triangulation never runs directly on longitude/latitude degrees.

```text
source CRS → WGS84 anchor/bounds → local AEQD East-North metres
```

Internal/OBJ coordinates are `(E, N, U)`. The GLB exporter applies only the fixed rigid mapping `(E, N, U) → (E, U, -N)`. Cesium builds an `eastNorthUpToFixedFrame` matrix at the manifest anchor and does not add a second manual 90-degree rotation.

## Installation

Python 3.10 or newer is required.

```bash
python -m pip install .
```

For development and validation:

```bash
python -m pip install ".[dev]"
```

All production dependencies are cross-platform and installed from PyPI: GeoPandas/Pyogrio, Shapely, PyProj, NumPy, Mapbox Earcut, and Trimesh.

## CLI

Inspect the dataset without generating models:

```bash
shp2model inspect examples/building/building.shp
```

Convert to the complete output protocol:

```bash
shp2model convert examples/building/building.shp --output dist/building --default-height 12
```

Use source attributes for extrusion and base height:

```bash
shp2model convert input.shp --output dist/city --height-field HEIGHT --base-field BASE --default-height 10 --default-base 0 --height-scale 1 --invalid-geometry repair --on-feature-error fail
```

PowerShell uses the same single-line commands. Important options are:

- `--formats obj,glb`: one or both formats; the default is both.
- `--height-field` / `--default-height`: extrusion height, always validated as a finite positive value.
- `--base-field` / `--default-base`: relative base elevation.
- `--height-scale`: converts source height units to metres.
- `--source-crs`: explicit CRS override when `.prj` is absent or must be replaced.
- `--anchor lon,lat,height`: fixed reproducible geographic anchor.
- `--invalid-geometry strict|repair|skip`: invalid geometry policy.
- `--on-feature-error fail|skip`: feature-level failure policy.
- `--metadata-field FIELD`: repeat to limit properties exposed in `model.structure.json`.
- `--overwrite`: explicitly replace an existing output directory.
- `--no-base`: create an open mesh; watertight publication is no longer required.
- `--no-site`: generate model assets without assembling the two-scene website.

Conversion uses a sibling temporary directory. The final output directory is replaced only after every requested export and metadata file succeeds, so a failed conversion is not mistaken for a complete build.

Validate the exported GLB independently against its manifest:

```bash
shp2model validate dist/building/model.glb --manifest dist/building/model.manifest.json
```

Serve the generated website locally:

```bash
shp2model serve dist/building/site --open
```

Exit codes are stable: `0` success, `2` CLI/configuration, `3` input/CRS, `4` geometry/mesh, `5` export, and `6` preview server.

## Project model inspector

The `/viewer/` scene is a lightweight diagnostic workbench, not an editor. It provides:

- orbit, pan, zoom, automatic fitting, perspective/orthographic cameras, and six orthogonal views;
- solid, wireframe, solid-plus-wireframe, normal, backface, grid, axes, and bounds controls;
- independent visibility for roof, exterior wall, hole wall, and base surfaces;
- triangle picking back to source feature, part, primitive, surface type, height, area, properties, and diagnostics;
- Python report comparison for counts, watertight state, non-manifold edges, degenerates, duplicates, and volume;
- issue highlighting and an explicit PASS/WARNING/FAIL publication state.

The browser never triangulates or repairs the mesh.

## Cesium viewer

The `/cesium/` scene loads the exact same `model.glb`, creates the ENU model matrix from `model.manifest.json`, flies to the model bounds, and exposes anchor, ENU axes, WGS84 bounds, visibility, opacity, and backface controls. It uses an ellipsoid scene and needs no Cesium ion token.

## Tests and local checks

```bash
python -m ruff check src tests
python -m mypy src/shp2model
python -m pytest -q
cd web
npm ci
npm audit
npm run check
npm run build
```

The test suite includes unit, property, integration, and regression-oriented cases for concavity, holes, MultiPolygon, winding, repair, wall counts, coordinate axes, height parsing, output metadata, GLB reloading, and deployable site assembly.

## GitHub automation

- `CI`: runs Ruff, strict Mypy, Pytest, sample conversion, exported-GLB validation, npm audit, route checks, and Vite builds across Ubuntu/Windows and Python 3.10/3.12.
- `Build sample artifact`: inspects and converts the committed sample for pull requests, writes mesh statistics to the job summary, and uploads the complete deployable output.
- `Deploy Pages`: rebuilds the official sample on `master`, blocks on tests and mesh validation, uploads a Pages artifact, and deploys both viewers with minimum Pages/OIDC permissions.

Generated model binaries remain CI artifacts and are not committed to Git history.

## Repository layout

```text
src/shp2model/     Python package and CLI
web/               Vite multi-page model/Cesium viewers
tests/             unit, property, integration, regression fixtures
examples/building/ complete sample Shapefile sidecars
docs/              architecture and implementation specification
.github/workflows/ CI, sample artifacts, and Pages deployment
```

## Migration from the legacy scripts

`main.py`, `shp2obj.py`, coordinate/rotation/normal post-processing scripts, visualization-only tests, generated root binaries, and the private Aspose wheel have been removed. Use `shp2model convert` instead. The output axes and metadata are explicit, so legacy `building.txt` center arrays must be replaced with `model.manifest.json` anchor data.

## Scope boundary

The first complete version intentionally does not implement textures, realistic roof shapes, DEM sampling, browser-side SHP upload, LOD, or 3D Tiles. A warning is emitted when a single local frame exceeds the configured span. Large multi-city datasets should use a future tiling pipeline rather than enlarging one GLB.

## License

MIT. See [LICENSE](LICENSE).
