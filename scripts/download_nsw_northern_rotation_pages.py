from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import requests

from australia.tls import inject_windows_truststore

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "raw" / "australia" / "NSW_northern_rotation_pages"
LOG_PATH = ROOT / "logs" / "nsw_northern_rotation_download.log"
BASE = "https://mapprod1.environment.nsw.gov.au/arcgis/rest/services/Landuse/LandUse2017/MapServer/0/query"
WHERE = "TertiaryALUMLUSE IN (430,436,336)"
GEOMETRY = {
    "xmin": 147.0,
    "ymin": -31.5,
    "xmax": 151.5,
    "ymax": -28.5,
    "spatialReference": {"wkid": 4326},
}
OUT_FIELDS = "OBJECTID,SecondaryALUMLUSE,TertiaryALUMLUSE,Commodities,Secondary,Tertiary,Commodity,Area_Ha"
PAGE_SIZE = 1000

LOGGER = logging.getLogger("nsw_northern_rotation")


def log_progress(message: str, *args: object) -> None:
    LOGGER.info(message, *args)


def get_count() -> int:
    response = requests.get(
        BASE,
        params={
            "where": WHERE,
            "geometry": json.dumps(GEOMETRY),
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "returnCountOnly": "true",
            "f": "json",
        },
        timeout=120,
        verify=True,
    )
    response.raise_for_status()
    payload = response.json()
    if "count" not in payload:
        raise RuntimeError(f"NSW count response invalid: {payload}")
    return int(payload["count"])


def valid_page(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(payload.get("features"), list)
    except (OSError, json.JSONDecodeError):
        return False


def main() -> int:
    inject_windows_truststore()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_PATH, encoding="utf-8")],
    )

    count = get_count()
    log_progress("server_count=%d page_size=%d", count, PAGE_SIZE)

    for offset in range(0, count, PAGE_SIZE):
        page_number = offset // PAGE_SIZE + 1
        page_path = OUT_DIR / f"northern_rotation_page_{page_number:03d}_offset_{offset:05d}.json"
        if valid_page(page_path):
            payload = json.loads(page_path.read_text(encoding="utf-8"))
            log_progress("skip page=%d offset=%d features=%d file=%s", page_number, offset, len(payload["features"]), page_path.name)
            continue

        response = requests.get(
            BASE,
            params={
                "where": WHERE,
                "geometry": json.dumps(GEOMETRY),
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": OUT_FIELDS,
                "returnGeometry": "true",
                "outSR": "4326",
                "maxAllowableOffset": "0.001",
                "geometryPrecision": "6",
                "resultOffset": str(offset),
                "resultRecordCount": str(PAGE_SIZE),
                "f": "json",
            },
            timeout=300,
            verify=True,
        )
        response.raise_for_status()
        payload = response.json()
        features = payload.get("features")
        if not isinstance(features, list):
            raise RuntimeError(f"Page {page_number} returned invalid features: {payload}")

        temporary = page_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload), encoding="utf-8")
        temporary.replace(page_path)
        log_progress("saved page=%d offset=%d features=%d size=%d file=%s", page_number, offset, len(features), page_path.stat().st_size, page_path.name)

    log_progress("complete count=%d pages=%d out_dir=%s", count, (count + PAGE_SIZE - 1) // PAGE_SIZE, OUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
