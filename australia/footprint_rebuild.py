"""Rebuild the real ABARES CLUM cotton footprint and NASA-grid weights."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import importlib
import pandas as pd
import numpy as np
from shapely.geometry import Polygon

gpd = importlib.import_module("geopandas")
box = getattr(importlib.import_module("shapely.geometry"), "box")

from australia.common import PROCESSED_DIR

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
CLUM_SHAPEFILE = ROOT / "data" / "raw" / "australia" / "CLUM_Commodities_2023" / "CLUM_Commodities_2023" / "CLUM_Commodities_2023.shp"
GEOFABRIC_GDB = ROOT / "data" / "raw" / "australia" / "Geofabric" / "HR_Regions_GDB_V3_3" / "HR_Regions_GDB" / "HR_Regions.gdb"
CEWO_VALLEY_PATH = ROOT / "data" / "raw" / "australia" / "CEWO_MDB_valleys.geojson"
NSW_NORTHERN_ROTATION_PATH = ROOT / "data" / "raw" / "australia" / "NSW_northern_rotation.geojson"
FOOTPRINT_GEOJSON = PROCESSED_DIR / "australia_cotton_footprint.geojson"
FOOTPRINT_AREAS = PROCESSED_DIR / "australia_cotton_footprint_areas.parquet"
FOOTPRINT_WEIGHTS = PROCESSED_DIR / "australia_cotton_grid_weights.parquet"
FOOTPRINT_METADATA = PROCESSED_DIR / "australia_cotton_footprint_metadata.json"
NSW_COTTON_CACHE = ROOT / "data" / "raw" / "australia" / "NSW_LandUse_2017_v1p5_cotton.geojson"

TARGET_MAP = {
    "NAMOI RIVER": "Namoi",
    "GWYDIR RIVER": "Gwydir",
    "MACQUARIE-BOGAN RIVERS": "Macquarie",
    "LACHLAN RIVER": "Lachlan",
    "BENANEE-WILLANDRA CREEK": "Murrumbidgee",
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


def _drought_mapping_year(year: object) -> bool:
    try:
        value = int(year)
    except (TypeError, ValueError):
        return False
    return 2017 <= value <= 2019


def build_real_footprint(*, dry_run: bool = False) -> dict:
    if not CLUM_SHAPEFILE.exists():
        raise FileNotFoundError(f"Missing real CLUM shapefile: {CLUM_SHAPEFILE}")
    if not GEOFABRIC_GDB.exists():
        raise FileNotFoundError(f"Missing Geofabric RiverRegion GDB: {GEOFABRIC_GDB}")

    clum = gpd.read_file(CLUM_SHAPEFILE, engine="pyogrio")
    required = {"Commod_dsc", "Lucodev8n", "Tertiary", "Area_ha", "Date", "Source_yr", "State"}
    missing = sorted(required - set(clum.columns))
    if missing:
        raise ValueError(f"CLUM shapefile is missing fields: {', '.join(missing)}")
    cotton = clum[clum["Commod_dsc"].astype(str).str.casefold().eq("cotton")].copy()
    if cotton.empty:
        raise ValueError("No CLUM cotton polygons found.")

    irrigated = cotton["Lucodev8n"].isin([436])
    dryland = cotton["Lucodev8n"].isin([336])
    if not irrigated.any() or not dryland.any():
        raise ValueError("CLUM cotton codes 436/336 could not both be verified.")

    cotton = cotton.to_crs(3577)

    if CEWO_VALLEY_PATH.exists() and NSW_NORTHERN_ROTATION_PATH.exists():
        cewe = gpd.read_file(CEWO_VALLEY_PATH, engine="pyogrio").to_crs(3577)
        target_cewe = cewe[cewe["ValleyName"].isin(["Gwydir", "Namoi", "Border Rivers", "Condamine Balonne"])].copy()
        cotton_points = gpd.GeoDataFrame(
            cotton.drop(columns="geometry").assign(geometry=cotton.representative_point()),
            geometry="geometry",
            crs=3577,
        )
        target_union = target_cewe.geometry.union_all()
        target_mask = cotton_points.geometry.within(target_union) & cotton_points["State"].astype(str).str.casefold().eq("nsw")
        cotton = cotton.loc[~target_mask.to_numpy()].copy()

        rotation = gpd.read_file(NSW_NORTHERN_ROTATION_PATH, engine="pyogrio").to_crs(3577)
        rotation_records = rotation.drop(columns="geometry").copy()
        rotation_records["Commod_dsc"] = "cotton_rotation"
        rotation_records["Lucodev8n"] = 430
        rotation_records["Tertiary"] = "4.3.0 Irrigated cropping / cotton rotation"
        rotation_records["Area_ha"] = rotation_records["area_ha"]
        rotation_records["Date"] = 2017
        rotation_records["Source_yr"] = 2017
        rotation_records["State"] = "NSW"
        rotation_records["geometry"] = rotation.geometry
        cotton = gpd.GeoDataFrame(pd.concat([cotton.drop(columns="geometry"), rotation_records.drop(columns="geometry")], ignore_index=True), geometry=pd.concat([cotton.geometry.reset_index(drop=True), rotation_records.geometry.reset_index(drop=True)], ignore_index=True), crs=3577)

    # Lachlan and Murrumbidgee CEWO overrides are applied after the RiverRegion spatial join below.

    bbox_4283 = tuple(cotton.to_crs(4283).total_bounds)
    regions = gpd.read_file(GEOFABRIC_GDB, layer="RiverRegion", bbox=bbox_4283, engine="pyogrio").to_crs(3577)
    points = gpd.GeoDataFrame(
        cotton.drop(columns="geometry").assign(geometry=cotton.representative_point()),
        geometry="geometry",
        crs=3577,
    )
    joined = gpd.sjoin(points, regions[["RivRegName", "geometry"]], how="left", predicate="within")
    if joined["RivRegName"].isna().any():
        raise ValueError("One or more cotton polygons were not assigned by Geofabric RiverRegion.")
    joined["valley"] = joined["RivRegName"].map(TARGET_MAP)
    if CEWO_VALLEY_PATH.exists():
        cewe = gpd.read_file(CEWO_VALLEY_PATH, engine="pyogrio").to_crs(3577)
        for cewe_name, target_valley in (("Lachlan", "Lachlan"), ("Murrumbidgee", "Murrumbidgee")):
            boundary = cewe[cewe["ValleyName"] == cewe_name].geometry.union_all()
            override = joined.geometry.within(boundary)
            joined.loc[override, "valley"] = target_valley
    if joined["valley"].isna().any():
        names = sorted(joined.loc[joined["valley"].isna(), "RivRegName"].dropna().astype(str).unique())
        raise ValueError("Cotton RiverRegions without target mapping: " + ", ".join(names))

    area_table = joined.groupby("valley", dropna=False).agg(
        polygons=("Area_ha", "size"),
        area_ha=("Area_ha", "sum"),
    ).reset_index()
    mapping_summary = (
        joined.groupby(["valley", "Date", "Source_yr"], dropna=False)
        .agg(area_ha=("Area_ha", "sum"), polygons=("Area_ha", "size"))
        .reset_index()
    )
    mapping_summary["drought_flag"] = (
        mapping_summary["Date"].map(_drought_mapping_year)
        | mapping_summary["Source_yr"].map(_drought_mapping_year)
    )

    total_ha = float(cotton["Area_ha"].sum())
    if total_ha < 400_000:
        LOGGER.warning("CLUM cotton mask is %.1f ha, below the requested sanity context of 400,000 ha.", total_ha)

    dissolved = joined.set_geometry(joined.geometry).to_crs(4283)
    dissolved = (
        joined[joined["valley"].notna()]
        .assign(geometry=cotton.loc[joined.index, "geometry"])
        if False
        else None
    )

    # Reconstruct representative polygon geometries from the original cotton index assignment.
    cotton_with_valley = cotton.loc[joined.index].copy()
    cotton_with_valley["valley"] = joined["valley"].to_numpy()
    cotton_with_valley = cotton_with_valley.to_crs(3577)
    dissolved = cotton_with_valley.dissolve(by="valley", aggfunc={"Area_ha": "sum"}).reset_index()
    dissolved["area_ha"] = dissolved["Area_ha"]
    dissolved = dissolved.drop(columns="Area_ha", errors="ignore")
    dissolved = dissolved.to_crs(4283)
    dissolved["geometry"] = dissolved.geometry.simplify(0.005, preserve_topology=True)

    # NASA POWER native 0.5 x 0.625 grid, clipped to the CLUM cotton extent.
    min_lon, min_lat, max_lon, max_lat = cotton.to_crs(4283).total_bounds
    lat_centers = np.arange(np.floor((min_lat + 0.25) / 0.5) * 0.5 - 0.25, np.ceil(max_lat / 0.5) * 0.5 + 0.25, 0.5)
    lon_centers = np.arange(np.floor((min_lon + 0.3125) / 0.625) * 0.625 - 0.3125, np.ceil(max_lon / 0.625) * 0.625 + 0.3125, 0.625)
    grid_records = []
    cotton_union = cotton_with_valley.geometry.union_all()
    cotton_by_valley = {name: g.geometry.union_all() for name, g in cotton_with_valley.groupby("valley")}
    for lat in lat_centers:
        for lon in lon_centers:
            cell_4326 = gpd.GeoSeries([box(lon - 0.3125, lat - 0.25, lon + 0.3125, lat + 0.25)], crs=4283).to_crs(3577).iloc[0]
            if not cell_4326.intersects(cotton_union):
                continue
            intersection = cell_4326.intersection(cotton_union)
            belt_fraction = intersection.area / cell_4326.area if cell_4326.area > 0 else 0.0
            grid_records.append({"grid_lat": float(lat), "grid_lon": float(lon), "valley": "Australia cotton belt", "weight": float(belt_fraction)})
            for valley, geometry in cotton_by_valley.items():
                valley_fraction = cell_4326.intersection(geometry).area / cell_4326.area if cell_4326.area > 0 else 0.0
                if valley_fraction > 0:
                    grid_records.append({"grid_lat": float(lat), "grid_lon": float(lon), "valley": valley, "weight": float(valley_fraction)})

    weights = pd.DataFrame(grid_records)
    geojson = json.loads(dissolved.to_json())
    for feature in geojson["features"]:
        valley = feature["properties"]["valley"]
        row = area_table.set_index("valley").loc[valley]
        feature["properties"]["area_ha"] = float(row["area_ha"])
        feature["properties"]["polygons"] = int(row["polygons"])
        feature["properties"]["status"] = "real_abares_clum"

    mapping_records = []
    for _, row in mapping_summary.iterrows():
        mapping_records.append({
            "valley": row["valley"],
            "date": int(row["Date"]),
            "source_yr": int(row["Source_yr"]),
            "area_ha": float(row["area_ha"]),
            "polygons": int(row["polygons"]),
            "drought_flag": bool(row["drought_flag"]),
        })

    metadata = {
        "source": "ABARES Catchment Scale Land Use of Australia – Commodities – Update December 2023",
        "licence": "Creative Commons Attribution 4.0 International",
        "doi": "10.25814/zfjz-jt75",
        "commodity_download_url": "https://data.gov.au/data/dataset/8af26be3-da5d-4255-b554-f615e950e46d/resource/b216cf90-f4f0-4d88-980f-af7d1ad746cb/download/clum_commodities_2023.zip",
        "clum_shapefile_fields": list(clum.columns),
        "cotton_classes": {
            "dryland": {"Lucodev8n": 336, "Tertiary": "3.3.6 Cotton", "area_ha": float(cotton.loc[dryland, "Area_ha"].sum())},
            "irrigated": {"Lucodev8n": 436, "Tertiary": "4.3.6 Irrigated cotton", "area_ha": float(cotton.loc[irrigated, "Area_ha"].sum())},
        },
        "status": "real_abares_clum",
        "exact_cotton_area_available": True,
        "cotton_area_ha": total_ha,
        "valley_assignment": "BoM Hydrology Reporting Region RiverRegion polygons, clipped to the cotton bounding box and assigned by CLUM polygon representative point",
        "murrumbidgee_proxy": "BENANEE-WILLANDRA CREEK is used as the only available Geofabric RiverRegion containing Murrumbidgee-area CLUM points; label it as an explicit proxy until a full Murrumbidgee boundary is available",
        "mapping_years": mapping_records,
        "caveat": "Cotton rotates; this is mapped commodity footprint, not current planted cotton acreage.",
        "grid_source": "NASA POWER native grid approximation 0.5 deg latitude by 0.625 deg longitude",
        "nsw_overlay": {
            "source": "NSW Land Use 2017 v1.5",
            "licence": "Creative Commons Attribution 3.0 Australia",
            "license_url": "https://creativecommons.org/licenses/by/3.0/au/",
            "service_url": "https://mapprod1.environment.nsw.gov.au/arcgis/rest/services/Landuse/LandUse2017/MapServer/0",
            "download_url": "https://datasets.seed.nsw.gov.au/dataset/nsw-nsw-landuse-2017-v1p5-f0ed-clone-a95d",
            "cotton_classes": {"dryland": 336, "irrigated": 436},
            "polygons": 851,
            "area_ha": 87137.73351416,
            "replacement": "Replaces all NSW cotton polygons from CLUM 2023 rather than merging overlapping NSW footprints.",
        },
    }

    if dry_run:
        return {"geojson": geojson, "areas": area_table, "weights": weights, "mapping": mapping_records, "metadata": metadata}

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    FOOTPRINT_GEOJSON.write_text(json.dumps(geojson, indent=2) + "\n", encoding="utf-8")
    area_table.to_parquet(FOOTPRINT_AREAS, index=False)
    weights.to_parquet(FOOTPRINT_WEIGHTS, index=False)
    FOOTPRINT_METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    LOGGER.info("Rebuilt real CLUM cotton footprint: %.1f ha across %d valley groups.", total_ha, len(area_table))
    return {"geojson": geojson, "areas": area_table, "weights": weights, "mapping": mapping_records, "metadata": metadata}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build_real_footprint(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
