"""Australian cotton footprint reference and per-valley weather-grid weights.

The module uses the CC-BY-4.0 ABARES December 2023 CLUM as the intended source.
It does not infer cotton from approximate polygons silently. Without a verified
cotton-class commodity file or ArcGIS cotton dataset, it writes a source-status
record and an explicit incomplete-reference map rather than claiming exact areas.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from australia.common import (
    ROOT_DIR,
    PROCESSED_DIR,
)

LOGGER = logging.getLogger(__name__)
SOURCE = "ABARES Catchment Scale Land Use of Australia 2023"
FOOTPRINT_GEOJSON = PROCESSED_DIR / "australia_cotton_footprint.geojson"
FOOTPRINT_AREAS = PROCESSED_DIR / "australia_cotton_footprint_areas.parquet"
FOOTPRINT_WEIGHTS = PROCESSED_DIR / "australia_cotton_grid_weights.parquet"
FOOTPRINT_METADATA = PROCESSED_DIR / "australia_cotton_footprint_metadata.json"

CLUM_COMMODITIES_URL = "https://www.agriculture.gov.au/sites/default/files/documents/CLUM_Commodities_2023.zip"
CLUM_METADATA_URL = "https://www.agriculture.gov.au/abares/aclump/land-use/catchment-scale-land-use-and-commodities-update-2023"
CLUM_IMAGE_URL = "https://di-daa.img.arcgis.com/arcgis/rest/services/Land_and_vegetation/Catchment_Scale_Land_Use_Agricultural_Industries/ImageServer"

VALLEY_CENTROIDS = {
    "Namoi": (-30.55, 149.60),
    "Gwydir": (-29.40, 150.30),
    "Macquarie": (-32.15, 148.15),
    "Lachlan": (-33.40, 147.20),
    "Murrumbidgee": (-35.10, 145.80),
    "Border Rivers": (-28.75, 151.20),
    "Condamine-Balonne / Darling Downs": (-27.55, 151.20),
    "Darling (lower)": (-31.50, 143.50),
    "Central Queensland": (-23.80, 149.20),
}

VALLEY_BOXES = {
    "Namoi": [(149.0, -31.1), (150.2, -31.1), (150.2, -29.8), (149.0, -29.8)],
    "Gwydir": [(149.7, -30.2), (151.0, -30.2), (151.0, -28.8), (149.7, -28.8)],
    "Macquarie": [(147.1, -33.0), (149.0, -33.0), (149.0, -31.2), (147.1, -31.2)],
    "Lachlan": [(146.0, -34.5), (149.0, -34.5), (149.0, -32.5), (146.0, -32.5)],
    "Murrumbidgee": [(144.5, -35.8), (147.2, -35.8), (147.2, -34.2), (144.5, -34.2)],
    "Border Rivers": [(150.2, -29.6), (152.0, -29.6), (152.0, -28.0), (150.2, -28.0)],
    "Condamine-Balonne / Darling Downs": [(149.5, -28.8), (151.8, -28.8), (151.8, -26.8), (149.5, -26.8)],
    "Darling (lower)": [(141.5, -33.0), (145.0, -33.0), (145.0, -29.8), (141.5, -29.8)],
    "Central Queensland": [(147.5, -25.5), (151.0, -25.5), (151.0, -22.5), (147.5, -22.5)],
}


def _box_feature(name: str) -> dict[str, Any]:
    coordinates = [VALLEY_BOXES[name] + [VALLEY_BOXES[name][0]]]
    return {
        "type": "Feature",
        "properties": {"valley": name, "status": "provisional_reference_polygon"},
        "geometry": {"type": "Polygon", "coordinates": coordinates},
    }


def build_footprint_reference(*, dry_run: bool = False) -> dict[str, Any]:
    """Build an explicit reference map; no exact cotton area is claimed without CLUM."""
    geojson = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
        "features": [_box_feature(name) for name in VALLEY_BOXES],
    }
    areas = [
        {"valley": name, "area_ha": 0.0, "status": "not_verified_from_cotton_commodity_data"}
        for name in VALLEY_BOXES
    ]
    weight_rows = [
        {"valley": name, "grid_lat": VALLEY_CENTROIDS[name][0], "grid_lon": VALLEY_CENTROIDS[name][1], "weight": 1.0}
        for name in VALLEY_BOXES
    ]
    metadata = {
        "source": SOURCE,
        "licence": "Creative Commons Attribution 4.0 International",
        "source_url": CLUM_METADATA_URL,
        "commodity_download_url": CLUM_COMMODITIES_URL,
        "image_service_url": CLUM_IMAGE_URL,
        "status": "provisional_reference_only",
        "caveat": "Cotton rotates; this map is a region reference and is not a claim of current planted cotton or exact CLUM commodity area.",
        "boundary_source": "Bureau of Meteorology Geofabric is the intended catchment boundary source; it is CC BY 4.0.",
        "exact_cotton_area_available": False,
    }
    if dry_run:
        return {"geojson": geojson, "areas": areas, "weights": weight_rows, "metadata": metadata}

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    FOOTPRINT_GEOJSON.write_text(json.dumps(geojson, indent=2) + "\n", encoding="utf-8")
    FOOTPRINT_METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    import pandas as pd
    pd.DataFrame(areas).to_parquet(FOOTPRINT_AREAS, index=False)
    pd.DataFrame(weight_rows).to_parquet(FOOTPRINT_WEIGHTS, index=False)
    LOGGER.info("Wrote provisional Australian cotton footprint reference; exact area was not claimed.")
    return {"geojson": geojson, "areas": areas, "weights": weight_rows, "metadata": metadata}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build_footprint_reference(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
