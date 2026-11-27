# GIS Data Engineering Documentation — Krushi Samruddhi Odisha AI

## 1. Authoritative Spatial Data Source
- **Dataset:** Survey of India Administrative Boundary Database (`DATASETS/GIS/ODISHA/ODISHA.shp`)
- **Format:** ESRI Shapefile (`.shp` 130.46 MB, `.dbf` 29.11 MB, `.shx` 424 KB, `.prj` 484 B)
- **Feature Count:** `53,025` polygon features covering Odisha's 30 districts (revenue villages, forest blocks, and water bodies)
- **Source Coordinate Reference System (`ODISHA.prj`):** Projected Lambert Conformal Conic (`LCC_WGS84`):
  `+proj=lcc +lat_1=12.472944 +lat_2=35.172806 +lat_0=24 +lon_0=80 +x_0=4000000 +y_0=4000000 +datum=WGS84 +units=m +no_defs`
- **Target Web GIS CRS:** `EPSG:4326` (`WGS84` longitude/latitude decimal degrees)

## 2. Geometry & Attribute Audit Results
Executed via `PROJECT/backend/build_gis_layers.py` (`gis_cache/gis_engineering_audit.json`):
- **Total Shapefile Polygons:** `53,025`
- **Unique Non-Empty `Vill_LGD` Identifiers Indexed:** `50,578`
- **Polygons Without `Vill_LGD` (Uninhabited Forest/Reserve Blocks):** `46`
- **Empty Geometries:** `0`
- **Self-Intersecting / Invalid Polygons Repaired Safely (`shapely.validation.make_valid`):** `20`
- **MySQL Villages (`49,413` total) Matched to Single Verified GIS Polygon:** `48,749` (`98.66%` exact LGD coverage; `0` ambiguous multi-matches; `664` unmatched villages left `NULL` without fabrication).

## 3. Performance & Architectural Upgrades
1. **O(1) LGD Spatial Index (`village_lgd_index.json`):** Replaced the legacy $O(N)$ linear scan across 53,025 shapefile records per request with an in-memory dictionary mapping `Vill_LGD → shape_index`, reducing boundary lookup latency from `~2,500 ms` to `< 5 ms`.
2. **Dissolved District Layer (`odisha_districts_epsg4326.geojson`):** Used vectorized `GeoPandas` + `Pyogrio` C++ engine to dissolve all 53,025 village polygons by `District`, compute exact projected area in $\text{km}^2$, simplify boundaries (`250 m` tolerance, `preserve_topology=True`), reproject to `EPSG:4326`, and join live MySQL `district_id`, Odia names, block counts, GP counts, and village counts.
3. **Strict Non-Fabrication Policy:** When a village lacks an LGD code or has no matching polygon in `ODISHA.shp` (`664` villages), `/api/gis/villages/<id>/boundary` returns `HTTP 404` with a clear explanation rather than drawing synthetic buffers or circles.
