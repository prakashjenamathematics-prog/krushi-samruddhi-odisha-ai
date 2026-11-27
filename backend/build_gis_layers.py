import json
import os
import time
from pathlib import Path

import geopandas as gpd
import pymysql
import shapefile
from dotenv import load_dotenv
from pyproj import CRS
from shapely.validation import make_valid

from project_paths import BACKEND_DIR, DATASETS_DIR

load_dotenv(BACKEND_DIR / ".env")

GIS_FILE = DATASETS_DIR / "GIS" / "ODISHA" / "ODISHA.shp"
CACHE_DIR = BACKEND_DIR / "gis_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

LGD_INDEX_FILE = CACHE_DIR / "village_lgd_index.json"
DISTRICTS_GEOJSON_FILE = CACHE_DIR / "odisha_districts_epsg4326.geojson"
GIS_AUDIT_JSON_FILE = CACHE_DIR / "gis_engineering_audit.json"

SOURCE_CRS = CRS.from_proj4(
    "+proj=lcc +lat_1=12.472944 +lat_2=35.172806 +lat_0=24 +lon_0=80 "
    "+x_0=4000000 +y_0=4000000 +datum=WGS84 +units=m +no_defs"
)

DISTRICT_NAME_ALIASES = {
    "ANUGUL": "ANGUL",
    "ANGUL": "ANGUL",
    "BALESHWAR": "BALASORE",
    "BALASORE": "BALASORE",
    "BAUDA": "BOUDH",
    "BOUDH": "BOUDH",
    "DEBAGARH": "DEOGARH",
    "DEOGARH": "DEOGARH",
    "JAGATSINGHAPUR": "JAGATSINGHPUR",
    "JAGATSINGHPUR": "JAGATSINGHPUR",
    "JAJAPUR": "JAJPUR",
    "JAJPUR": "JAJPUR",
    "KENDUJHAR": "KEONJHAR",
    "KEONJHAR": "KEONJHAR",
    "KHORDHA": "KHORDHA",
    "KHURDA": "KHORDHA",
    "NABARANGAPUR": "NABARANGPUR",
    "NABARANGPUR": "NABARANGPUR",
    "SONAPUR": "SONEPUR",
    "SUBARNAPUR": "SONEPUR",
    "SONEPUR": "SONEPUR",
}


def main():
    t0 = time.time()
    print("=" * 72)
    print("KRUSHI SAMRUDDHI ODISHA AI — VECTORIZED GEOPANDAS GIS PIPELINE")
    print("=" * 72)

    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    with conn.cursor() as cur:
        cur.execute("""
            SELECT d.district_id, d.district_name_en, d.district_name_or, d.latitude, d.longitude,
                   COUNT(DISTINCT b.block_id) AS block_count,
                   COUNT(DISTINCT gp.gp_id) AS gp_count,
                   COUNT(DISTINCT v.village_id) AS village_count
            FROM districts d
            LEFT JOIN blocks b ON b.district_id = d.district_id
            LEFT JOIN gram_panchayats gp ON gp.block_id = b.block_id
            LEFT JOIN villages v ON v.gp_id = gp.gp_id
            GROUP BY d.district_id
        """)
        db_districts = {row["district_name_en"].strip().upper(): row for row in cur.fetchall()}
    conn.close()

    print("[1/4] Building O(1) Vill_LGD -> shape_index lookup from DBF...")
    sf_reader = shapefile.Reader(str(GIS_FILE))
    fields = [f[0] for f in sf_reader.fields[1:]]
    lgd_col = fields.index("Vill_LGD")
    lgd_index = {}
    missing_lgd = 0
    for idx, rec in enumerate(sf_reader.iterRecords()):
        lgd = str(rec[lgd_col] or "").strip()
        if lgd:
            lgd_index[lgd] = idx
        else:
            missing_lgd += 1
    LGD_INDEX_FILE.write_text(json.dumps(lgd_index, separators=(",", ":")), encoding="utf-8")
    print(f"   Indexed {len(lgd_index):,} unique LGD codes (missing LGD in {missing_lgd:,} forest/water polygons).")

    print("[2/4] Reading ODISHA.shp via Pyogrio/GeoPandas C++ engine...")
    gdf = gpd.read_file(GIS_FILE, engine="pyogrio", columns=["District", "Dist_LGD", "Vill_LGD"])
    total_features = len(gdf)
    gdf = gdf.set_crs(SOURCE_CRS, allow_override=True)

    empty_geoms = int(gdf.geometry.isna().sum() + gdf.geometry.is_empty.sum())
    gdf = gdf[gdf.geometry.notna() & (~gdf.geometry.is_empty)].copy()

    invalid_mask = ~gdf.geometry.is_valid
    repaired_geoms = int(invalid_mask.sum())
    if repaired_geoms > 0:
        gdf.loc[invalid_mask, "geometry"] = gdf.loc[invalid_mask, "geometry"].apply(make_valid)

    gdf["District_Clean"] = gdf["District"].fillna("").astype(str).str.strip().str.upper()
    gdf = gdf[gdf["District_Clean"] != ""].copy()

    print("[3/4] Dissolving 53k village polygons into 30 Odisha District Boundaries & reprojecting to EPSG:4326...")
    # Simplify slightly in meters before dissolve for clean, fast district topology
    gdf["geometry"] = gdf.geometry.simplify(80.0, preserve_topology=True).buffer(0.01)
    dissolved = gdf.dissolve(by="District_Clean", as_index=False, aggfunc={"Dist_LGD": "first", "Vill_LGD": "count"})
    dissolved["area_sq_km"] = (dissolved.geometry.area / 1_000_000.0).round(2)
    dissolved["geometry"] = dissolved.geometry.simplify(250.0, preserve_topology=True)
    dissolved_wgs84 = dissolved.to_crs(epsg=4326)

    features = []
    for _, row in dissolved_wgs84.iterrows():
        dist_raw = row["District_Clean"]
        mapped_key = DISTRICT_NAME_ALIASES.get(dist_raw, dist_raw)
        db_info = db_districts.get(mapped_key)
        if not db_info:
            for k, v in db_districts.items():
                if k[:5] == mapped_key[:5]:
                    db_info = v
                    break

        geom_json = json.loads(gpd.GeoSeries([row.geometry]).to_json())["features"][0]["geometry"]
        props = {
            "gis_district_name": dist_raw,
            "dist_lgd": str(row["Dist_LGD"] or "").strip(),
            "district_id": db_info["district_id"] if db_info else None,
            "district_name_en": db_info["district_name_en"] if db_info else dist_raw.title(),
            "district_name_or": db_info["district_name_or"] if db_info else dist_raw.title(),
            "block_count": int(db_info["block_count"]) if db_info else 0,
            "gp_count": int(db_info["gp_count"]) if db_info else 0,
            "village_count": int(db_info["village_count"]) if db_info else 0,
            "gis_polygon_count": int(row["Vill_LGD"]),
            "area_sq_km": float(row["area_sq_km"]),
            "centroid_lat": float(db_info["latitude"]) if db_info and db_info["latitude"] else None,
            "centroid_lon": float(db_info["longitude"]) if db_info and db_info["longitude"] else None,
        }
        features.append({"type": "Feature", "properties": props, "geometry": geom_json})

    geojson_fc = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4326"}},
        "metadata": {
            "source": "Survey of India Administrative Boundary Database (ODISHA.shp)",
            "source_crs": "LCC_WGS84",
            "target_crs": "EPSG:4326",
            "district_count": len(features),
        },
        "features": features,
    }
    DISTRICTS_GEOJSON_FILE.write_text(
        json.dumps(geojson_fc, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    audit_summary = {
        "shapefile_path": str(GIS_FILE),
        "source_crs": "LCC_WGS84 (+proj=lcc +lat_1=12.472944 +lat_2=35.172806 +lat_0=24 +lon_0=80)",
        "target_crs": "EPSG:4326 (WGS84)",
        "total_shapefile_features": total_features,
        "indexed_unique_lgd_codes": len(lgd_index),
        "features_without_lgd": missing_lgd,
        "empty_geometries": empty_geoms,
        "repaired_invalid_geometries": repaired_geoms,
        "dissolved_districts": len(features),
        "processing_seconds": round(time.time() - t0, 2),
    }
    GIS_AUDIT_JSON_FILE.write_text(json.dumps(audit_summary, indent=2), encoding="utf-8")
    print("[4/4] GIS Pipeline Complete:", json.dumps(audit_summary, indent=2))


if __name__ == "__main__":
    main()
