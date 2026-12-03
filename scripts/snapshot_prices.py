"""Save today's Agmarknet prices as data/price_snapshot.json, the fallback when data.gov.in is unreachable."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hisaab.config import rules  # noqa: E402
from hisaab.prices import SNAPSHOT, _fetch  # noqa: E402

snapshot = {}
for commodity in ("Onion", "Potato", "Tomato", "Garlic", "Soyabean"):
    records = _fetch(commodity, rules()["agent"]["state"])
    snapshot[commodity] = {"fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"), "records": records}
    print(commodity, len(records))
SNAPSHOT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
