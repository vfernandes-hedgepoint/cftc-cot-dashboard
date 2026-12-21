from __future__ import annotations

import json
import logging
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon

from australia.common import PROCESSED_DIR

ROOT = Path(__file__).resolve().parents[1]
PAGE_DIR = ROOT / "data" / "raw" / "australia" / "NSW_northern_rotation_pages"
CEWO_PATH = ROOT / "data" / "raw" / "australia" / "CEWO_MDB_valleys.geojson"
GEOFABRIC_GDB = ROOT / "data" / "raw" / "australia" / "Geofabric" / "HR_Regions_GDB_V3_3" / "HR_Regions_GDB" / "HR_Regions.gdb"
OUTPUT_GEOJSON = ROOT / "data" / "raw" / "australia" / "NSW_northern_rotation.geojson"
OUTPUT_AREAS = ROOT / "data" / "processed" / "australia_nsw_northern_rotation_areas.parquet"
LOG_PATH = ROOT / "logs" / "nsw_northern_rotation_assignment.log"

LOGGER = logging.getLogger("nsw_northern_rotation")


def esri_polygon(feature: dict) -> Polygon | None:
    geometry = feature.get("geometry") or {}
    rings = geometry.get("rings") or []
    if not rings:
        return None
    return Polygon(rings[0], rings[1:])


def main() -> int:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[logging.StreamHandler(), logging.FileHandler(LOG_PATH, encoding="utf-8")])

    records = []
    for page_path in sorted(PAGE_DIR.glob("northern_rotation_page_*.json")):
        payload = json.loads(page_path.read_text(encoding="utf-8"))
        for feature in payload.get("features", []):
            polygon = esri_polygon(feature)
            if polygon is None or polygon.is_empty:
                continue
            attributes = feature.get("attributes") or {}
            records.append({
                "geometry": polygon,
                "OBJECTID": attributes.get("OBJECTID"),
                "TertiaryALUMLUSE": attributes.get("TertiaryALUMLUSE"),
                "Tertiary": attributes.get("Tertiary"),
                "Secondary": attributes.get("Secondary"),
                "Area_Ha": attributes.get("Area_Ha"),
            })

    if not records:
        raise RuntimeError("No northern NSW rotation polygons could be assembled.")

    frame = gpd.GeoDataFrame(records, geometry="geometry", crs=4326).to_crs(3577)

    cewe = gpd.read_file(CEWO_PATH, engine="pyogrio").to_crs(3577)
    cewe = cewe[cewe["ValleyName"].isin(["Gwydir", "Namoi", "Border Rivers"])].copy()

    river_regions = gpd.read_file(GEOFABRIC_GDB, layer="RiverRegion", engine="pyogrio").to_crs(3577)
    river_regions = river_regions[river_regions["RivRegName"].isin(["DARLING RIVER", "GWYDIR RIVER", "NAMOI RIVER", "BORDER RIVERS"])].copy()

    points = gpd.GeoDataFrame(
        frame.drop(columns="geometry").assign(geometry=frame.representative_point()),
        geometry="geometry",
        crs=3577,
    )

    points["valley"] = None
    for valley_name, cewe_name in (("Gwydir", "Gwydir"), ("Namoi", "Namoi")):
        boundary = cewe[cewe["ValleyName"] == cewe_name].geometry.union_all()
        mask = points.geometry.within(boundary)
        points.loc[mask, "valley"] = valley_name

    darling_boundary = river_regions[river_regions["RivRegName"] == "DARLING RIVER"].geometry.union_all()
    points.loc[points.geometry.within(darling_boundary), "valley"] = "Darling (lower)"

    border_boundary_3577 = cewe[cewe["ValleyName"] == "Border Rivers"].geometry.union_all()
    border_boundary_4326 = cewe[cewe["ValleyName"] == "Border Rivers"].to_crs(4326).geometry.union_all()
    points_4326 = points.to_crs(4326)
    mungindi_mask = (
        points_4326.geometry.within(border_boundary_4326)
        & points_4326.geometry.x.between(148.5, 149.5)
        & points_4326.geometry.y.between(-29.5, -28.5)
    )
    mungindi_indices = mungindi_mask[mungindi_mask].index
    points.loc[mungindi_indices, "valley"] = "Darling (lower)"

    assigned = points[points["valley"].notna()].copy()
    assigned = assigned.to_crs(3577)

    area_table = assigned.groupby("valley", dropna=False).agg(
        polygons=("Area_Ha", "size"),
        area_ha=("Area_Ha", "sum"),
    ).reset_index()

    dissolved = assigned.dissolve(by="valley", aggfunc={"Area_Ha": "sum"}).reset_index()
    dissolved["area_ha"] = dissolved["Area_Ha"]
    dissolved = dissolved.drop(columns="Area_Ha", errors="ignore").to_crs(4326)
    dissolved["geometry"] = dissolved.geometry.simplify(0.002, preserve_topology=True)

    geojson = json.loads(dissolved.to_json())
    for feature in geojson.get("features", []):
        valley = feature["properties"].get("valley")
        row = area_table.set_index("valley").loc[valley]
        feature["properties"]["area_ha"] = float(row["area_ha"])
        feature["properties"]["polygons"] = int(row["polygons"])
        feature["properties"]["status"] = "northern_nsw_rotation"

    OUTPUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT_GEOJSON.with_suffix(".tmp")
    temporary.write_text(json.dumps(geojson, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUTPUT_GEOJSON)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    area_temporary = OUTPUT_AREAS.with_suffix(".tmp")
    area_table.to_parquet(area_temporary, index=False)
    area_temporary.replace(OUTPUT_AREAS)

    LOGGER.info("assembled_features=%d assigned_features=%d area_ha=%.3f", len(frame), len(assigned), float(area_table["area_ha"].sum()))
    for _, row in area_table.sort_values("area_ha", ascending=False).iterrows():
        LOGGER.info("valley=%s polygons=%d area_ha=%.3f", row["valley"], int(row["polygons"]), float(row["area_ha"]))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
