import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from australia.footprint_rebuild import build_real_footprint
import json

result = build_real_footprint(dry_run=True)
report = {
    "total_ha": float(result["areas"]["area_ha"].sum()),
    "areas": result["areas"].sort_values("area_ha", ascending=False).to_dict("records"),
    "weights_rows": len(result["weights"]),
}
with open(ROOT / "logs" / "footprint_dry_run_report.json", "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
(ROOT / "logs" / "footpoint_dry_done.txt").write_text("done\n", encoding="utf-8")
