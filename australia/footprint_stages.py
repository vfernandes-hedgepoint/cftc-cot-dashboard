"""Small, resumable stages for rebuilding the Australian cotton footprint."""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon

try:
    from shapely import make_valid
except ImportError:
    make_valid = None

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw" / "australia"
CLUM_SHAPEFILE = RAW / "CLUM_Commodities_2023" / "CLUM_Commodities_2023" / "CLUM_Commodities_2023.shp"
GEOFABRIC_GDB = RAW / "Geofabric" / "HR_Regions_GDB_V3_3" / "HR_Regions_GDB" / "HR_Regions.gdb"
CEWO_PATH = RAW / "CEWO_MDB_valleys.geojson"
ROTATION_PAGE_DIR = RAW / "NSW_northern_rotation_pages"
PUBLISHED_WEIGHTS = ROOT / "data" / "reference" / "australia_published_cotton_area_weights.csv"

LOADED_GEOJSON = RAW / "australia_cotton_loaded_sources.geojson"
ASSIGNED_GEOJSON = RAW / "australia_cotton_assigned_sources.geojson"
ASSIGNED_PARQUET = PROCESSED / "australia_cotton_assigned_sources.parquet"
WEIGHTS_PARQUET = PROCESSED / "australia_cotton_grid_weights.parquet"
AREAS_PARQUET = PROCESSED / "australia_cotton_footprint_areas.parquet"
VALLEY_WEIGHTS = PROCESSED / "australia_cotton_valley_weights.parquet"
MAP_GEOJSON = PROCESSED / "australia_cotton_footprint.geojson"
METADATA_JSON = PROCESSED / "australia_cotton_footprint_metadata.json"

TARGET_MAP = {
    "NAMOI RIVER": "Namoi",
    "GWYDIR RIVER": "Gwydir",
    "MACQUARIE-BOGAN RIVERS": "Macquarie",
    "LACHLAN RIVER": "Lachlan",
    "BORDER RIVERS": "Border Rivers",
    "CONDAMINE-CULGOA RIVERS": "Condamine-Balonne / Darling Downs",
    "DARLING RIVER": "Darling (lower)",
    "MOONIE RIVER": "Condamine-Balonne / Darling Downs",
    "WARREGO RIVER": "Condamine-Balonne / Darling Downs",
    "PAROO RIVER": "Condamine-Balonne / Darling Downs",
    "FITZROY RIVER (QLD)": "Central Queensland",
    "BURDEKIN RIVER": "Central Queensland",
    "DALY RIVER": "Northern Territory",
    "ORD-PENTECOST RIVERS": "Ord",
    "SWAN COAST-AVON RIVER": "Other western Australia",
}

# Edge-sliver valleys (Ord ~8.6 ha, WA ~1.2 ha) excluded from the footprint.
DROP_VALLEYS = {"Ord", "Other western Australia", "Western Australia"}

LOGGER = logging.getLogger("australia_footprint_stages")


def elapsed(start: float) -> str:
    return f"{time.monotonic() - start:.1f}s"


def esri_polygon(feature: dict) -> Polygon | None:
    rings = (feature.get("geometry") or {}).get("rings") or []
    if not rings:
        return None
    try:
        return Polygon(rings[0], rings[1:])
    except Exception:
        return None


def stage_load() -> dict:
    start = time.monotonic()
    if not CLUM_SHAPEFILE.exists():
        raise FileNotFoundError(CLUM_SHAPEFILE)
    clum = gpd.read_file(CLUM_SHAPEFILE, engine="pyogrio")
    cotton = clum[clum["Commod_dsc"].astype(str).str.casefold().eq("cotton")].copy()
    cotton = cotton[cotton["Lucodev8n"].isin([336, 436])].copy()
    cotton["source"] = "CLUM_2023"
    cotton["source_polygon_id"] = cotton["OBJECTID"].astype(str)
    cotton = cotton[["source_polygon_id", "Commod_dsc", "Lucodev8n", "Tertiary", "Area_ha", "Date", "Source_yr", "State", "source", "geometry"]].copy()

    records = []
    for page in sorted(ROTATION_PAGE_DIR.glob("northern_rotation_page_*.json")):
        payload = json.loads(page.read_text(encoding="utf-8"))
        for feature in payload.get("features", []):
            polygon = esri_polygon(feature)
            attributes = feature.get("attributes") or {}
            code = int(attributes.get("TertiaryALUMLUSE") or 0)
            if code not in (336, 430, 436):
                continue
            if polygon is None or polygon.is_empty:
                continue
            records.append({
                "geometry": polygon,
                "source_polygon_id": f"NSW_ROT_{attributes.get('OBJECTID')}",
                "Commod_dsc": "cotton_rotation",
                "Lucodev8n": code,
                "Tertiary": attributes.get("Tertiary"),
                "Area_ha": float(attributes.get("Area_Ha") or 0.0),
                "Date": 2017,
                "Source_yr": 2017,
                "State": "NSW",
                "source": "NSW_LAND_USE_2017",
            })

    rotation = gpd.GeoDataFrame(records, geometry="geometry", crs=4326) if records else gpd.GeoDataFrame(columns=["geometry"], geometry="geometry", crs=4326)
    combined = gpd.GeoDataFrame(
        pd.concat([cotton.to_crs(4326), rotation], ignore_index=True),
        geometry="geometry",
        crs=4326,
    )
    LOADED_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    combined.to_file(LOADED_GEOJSON, driver="GeoJSON", engine="pyogrio")
    LOGGER.info("LOAD completed elapsed=%s clum_cotton=%d rotation=%d combined=%d bytes=%d", elapsed(start), len(cotton), len(rotation), len(combined), LOADED_GEOJSON.stat().st_size)
    return {"clum_cotton": len(cotton), "rotation": len(rotation), "combined": len(combined)}


def nasa_grid_cell(lat: float, lon: float) -> tuple[float, float]:
    grid_lat = float(np.floor((lat + 90.0) / 0.5) * 0.5 - 89.75)
    grid_lon = float(np.floor((lon + 180.0) / 0.625) * 0.625 - 179.6875)
    return grid_lat, grid_lon


def stage_assign() -> dict:
    start = time.monotonic()
    sources = gpd.read_file(LOADED_GEOJSON, engine="pyogrio")
    sources = sources.to_crs(3577)

    if not CEWO_PATH.exists():
        raise FileNotFoundError(CEWO_PATH)
    if not GEOFABRIC_GDB.exists():
        raise FileNotFoundError(GEOFABRIC_GDB)

    cewe = gpd.read_file(CEWO_PATH, engine="pyogrio").to_crs(3577)
    regions = gpd.read_file(GEOFABRIC_GDB, layer="RiverRegion", engine="pyogrio").to_crs(3577)

    representative = sources.representative_point()
    points = gpd.GeoDataFrame(sources.drop(columns="geometry").copy(), geometry=representative, crs=3577)

    points["valley"] = None

    northern_names = ["Gwydir", "Namoi", "Border Rivers"]

    for cewe_name, target in (("Gwydir", "Gwydir"), ("Namoi", "Namoi")):
        boundary = cewe[cewe["ValleyName"] == cewe_name].geometry.union_all()
        points.loc[points.geometry.within(boundary), "valley"] = target

    points_4326 = points.to_crs(4326)
    border_boundary = cewe[cewe["ValleyName"] == "Border Rivers"].to_crs(4326).geometry.union_all()
    mungindi = points_4326.geometry.within(border_boundary) & points_4326.geometry.x.between(148.5, 149.5) & points_4326.geometry.y.between(-29.5, -28.5)
    points.loc[mungindi[mungindi].index, "valley"] = "Darling (lower)"

    joined = gpd.sjoin(points, regions[["RivRegName", "geometry"]], how="left", predicate="within")
    joined["valley"] = joined["valley"].where(joined["valley"].notna(), joined["RivRegName"].map(TARGET_MAP))

    for cewe_name, target in (("Lachlan", "Lachlan"), ("Murrumbidgee", "Murrumbidgee")):
        boundary = cewe[cewe["ValleyName"] == cewe_name].geometry.union_all()
        override = joined.geometry.within(boundary)
        joined.loc[override, "valley"] = target

    northern_boundaries_4326 = cewe[cewe["ValleyName"].isin(northern_names)].to_crs(4326).geometry.union_all()
    joined_4326 = joined.to_crs(4326)
    clum_northern = (joined["source"] == "CLUM_2023") & joined_4326.geometry.within(northern_boundaries_4326)
    joined = joined.loc[~clum_northern].copy()

    points_with_cells = joined.to_crs(4326)
    rows = []
    for row in points_with_cells.itertuples(index=False):
        if pd.isna(row.valley) or str(row.valley) in DROP_VALLEYS:
            continue
        lat = float(row.geometry.y)
        lon = float(row.geometry.x)
        grid_lat, grid_lon = nasa_grid_cell(lat, lon)
        area_ha = float(row.Area_ha or 0.0)
        if area_ha <= 0:
            continue
        rows.append({
            "source_polygon_id": str(row.source_polygon_id),
            "valley": str(row.valley),
            "area_ha": area_ha,
            "grid_lat": grid_lat,
            "grid_lon": grid_lon,
            "point_lat": lat,
            "point_lon": lon,
            "source": str(row.source),
        })

    assigned = pd.DataFrame(rows)
    if assigned.empty:
        raise RuntimeError("No source polygons were assigned to valleys.")

    assigned.to_parquet(ASSIGNED_PARQUET, index=False)

    assigned_ids = set(assigned["source_polygon_id"].astype(str))
    assigned_geo = sources.to_crs(4326).copy()
    assigned_geo = assigned_geo[assigned_geo["source_polygon_id"].astype(str).isin(assigned_ids)].copy()
    assigned_lookup = assigned.set_index("source_polygon_id")["valley"].to_dict()
    assigned_geo["valley"] = assigned_geo["source_polygon_id"].astype(str).map(assigned_lookup)
    assigned_geo.to_file(ASSIGNED_GEOJSON, driver="GeoJSON", engine="pyogrio")

    LOGGER.info("ASSIGN completed elapsed=%s assigned_polygons=%d area_ha=%.3f", elapsed(start), len(assigned), assigned["area_ha"].sum())
    for valley, frame in assigned.groupby("valley"):
        LOGGER.info("ASSIGN valley=%s polygons=%d area_ha=%.3f", valley, len(frame), frame["area_ha"].sum())
    return {"assigned_polygons": len(assigned), "area_ha": float(assigned["area_ha"].sum())}


def stage_weights() -> dict:
    start = time.monotonic()
    assigned = pd.read_parquet(ASSIGNED_PARQUET)
    area_table = assigned.groupby("valley", as_index=False).agg(polygons=("source_polygon_id", "count"), area_ha=("area_ha", "sum")).sort_values("area_ha", ascending=False)
    area_table.to_parquet(AREAS_PARQUET, index=False)

    grid = assigned.groupby(["valley", "grid_lat", "grid_lon"], as_index=False)["area_ha"].sum()
    grid.rename(columns={"area_ha": "weight"}, inplace=True)

    belt = assigned.groupby(["grid_lat", "grid_lon"], as_index=False)["area_ha"].sum()
    belt.insert(1, "valley", "Australia cotton belt")
    belt.rename(columns={"area_ha": "weight"}, inplace=True)

    weights = pd.concat([grid, belt], ignore_index=True)
    weights.to_parquet(WEIGHTS_PARQUET, index=False)

    valley_weights = area_table[["valley", "area_ha"]].copy()
    valley_weights.rename(columns={"area_ha": "footprint_area_ha"}, inplace=True)
    valley_weights["whole_belt_weight"] = valley_weights["footprint_area_ha"] / valley_weights["footprint_area_ha"].sum()
    valley_weights.to_parquet(VALLEY_WEIGHTS, index=False)

    LOGGER.info("WEIGHTS completed elapsed=%s weight_rows=%d valley_rows=%d", elapsed(start), len(weights), len(valley_weights))
    for _, row in area_table.iterrows():
        LOGGER.info("WEIGHT valley=%s polygons=%d area_ha=%.3f", row["valley"], int(row["polygons"]), float(row["area_ha"]))
    return {"weight_rows": len(weights), "valley_rows": len(valley_weights)}


def stage_map() -> dict:
    start = time.monotonic()
    assigned = gpd.read_file(ASSIGNED_GEOJSON, engine="pyogrio").to_crs(4326)
    features = []
    area_lookup = pd.read_parquet(AREAS_PARQUET).set_index("valley")["area_ha"].to_dict()
    polygon_lookup = pd.read_parquet(AREAS_PARQUET).set_index("valley")["polygons"].to_dict()

    tolerance = 0.005
    for _, row in assigned.iterrows():
        geometry = row.geometry
        if geometry is None or geometry.is_empty:
            continue
        if make_valid is not None:
            geometry = make_valid(geometry)
        geometry = geometry.simplify(tolerance, preserve_topology=True)
        if geometry is None or geometry.is_empty:
            continue
        valley = str(row["valley"])
        features.append({
            "type": "Feature",
            "properties": {
                "valley": valley,
                "area_ha": float(area_lookup.get(valley, 0.0)),
                "polygons": int(polygon_lookup.get(valley, 0)),
                "status": "real_abares_clum",
            },
            "geometry": json.loads(gpd.GeoSeries([geometry], crs=4326).to_json())["features"][0]["geometry"],
        })

    payload = {"type": "FeatureCollection", "features": features}
    MAP_GEOJSON.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")

    if MAP_GEOJSON.stat().st_size > 2_000_000:
        tolerance = 0.01
        features = []
        for _, row in assigned.iterrows():
            geometry = row.geometry
            if make_valid is not None:
                geometry = make_valid(geometry)
            geometry = geometry.simplify(tolerance, preserve_topology=True)
            if geometry is None or geometry.is_empty:
                continue
            valley = str(row["valley"])
            features.append({
                "type": "Feature",
                "properties": {"valley": valley, "area_ha": float(area_lookup.get(valley, 0.0)), "polygons": int(polygon_lookup.get(valley, 0)), "status": "real_abares_clum"},
                "geometry": json.loads(gpd.GeoSeries([geometry], crs=4326).to_json())["features"][0]["geometry"],
            })
        MAP_GEOJSON.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")) + "\n", encoding="utf-8")

    LOGGER.info("MAP completed elapsed=%s features=%d bytes=%d tolerance=%.3f", elapsed(start), len(features), MAP_GEOJSON.stat().st_size, tolerance)
    return {"features": len(features), "bytes": MAP_GEOJSON.stat().st_size}


def stage_metadata() -> dict:
    start = time.monotonic()
    areas = pd.read_parquet(AREAS_PARQUET)
    weights = pd.read_parquet(WEIGHTS_PARQUET)
    metadata = {
        "source": "ABARES CLUM 2023 plus NSW Land Use 2017 northern rotation classes",
        "status": "real_abares_clum_with_nsw_rotation",
        "cotton_area_ha": float(areas["area_ha"].sum()),
        "valley_assignment": "Representative points with CEWO Lachlan/Murrumbidgee overrides and BoM RiverRegion otherwise",
        "murrumbidgee_boundary": "CEWO MDB valley boundary",
        "lachlan_boundary": "CEWO MDB valley boundary",
        "northern_nsw_rotation": "NSW Land Use 2017 Tertiary 430/436/336 in Gwydir, Namoi and Darling/Barwon-Mungindi area",
        "nsw_overlay": {"source": "NSW Land Use 2017 v1.5", "licence": "CC BY 3.0 AU", "classes": ["3.3.6 Cotton", "4.3.6 Irrigated cotton", "4.3.0 Irrigated cropping"]},
        "grid_weights_method": "Representative point area_ha summed by valley and NASA 0.5x0.625 grid cell",
        "excluded_valleys": sorted(DROP_VALLEYS),
        "weight_rows": int(len(weights)),
        "whole_belt_weight_basis": "footprint hectares per valley",
        "published_weights": str(PUBLISHED_WEIGHTS),
        "exact_cotton_area_available": True,
    }
    METADATA_JSON.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    LOGGER.info("METADATA completed elapsed=%s total_ha=%.3f bytes=%d", elapsed(start), metadata["cotton_area_ha"], METADATA_JSON.stat().st_size)
    return metadata


def configure_logging() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.StreamHandler(), logging.FileHandler(ROOT / "logs" / f"footprint_stages_{stamp}.log", encoding="utf-8")])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["load", "assign", "weights", "map", "metadata", "all"], default="all")
    args = parser.parse_args()
    configure_logging()
    stages = {
        "load": stage_load,
        "assign": stage_assign,
        "weights": stage_weights,
        "map": stage_map,
        "metadata": stage_metadata,
    }
    if args.stage == "all":
        for name in ("load", "assign", "weights", "map", "metadata"):
            LOGGER.info("STAGE start=%s", name)
            stages[name]()
    else:
        LOGGER.info("STAGE start=%s", args.stage)
        stages[args.stage]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
