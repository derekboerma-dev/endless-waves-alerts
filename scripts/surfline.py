#!/usr/bin/env python3
"""Surfline-dagwaarden ophalen (openbare kbyg-API, zonder inlog) voor alle spots met surfline_id.
Uitvoer: data/surfline/<datum>.json in hetzelfde formaat als de handmatige vergelijking van 11 nov:
{spot: {"days": [[datum, min_m, max_m], ...]}}. Bedoeld voor de vergelijking met de app (scripts/compare_surfline.py)."""
import datetime as dt
import json
import pathlib
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "spots.json").read_text())
URL = "https://services.surfline.com/kbyg/spots/forecasts/wave?spotId={}&days=16&intervalHours=1&units%5BwaveHeight%5D=M"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (endless-waves-alerts)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def main():
    out, today = {"fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "spots": {}}, dt.date.today()
    for r in CFG["regions"]:
        for s in r["spots"]:
            sid = s.get("surfline_id")
            if not sid:
                continue
            try:
                j = get(URL.format(sid))
            except Exception as e:  # noqa: BLE001
                print(s["name"], "mislukt:", e)
                continue
            off = (j.get("associated") or {}).get("utcOffset", 0)
            days = {}
            for w in (j.get("data") or {}).get("wave") or []:
                t = dt.datetime.fromtimestamp(w["timestamp"] + off * 3600, dt.timezone.utc)
                if 7 <= t.hour <= 11:  # ochtend, zoals de reisspots in de app
                    days.setdefault(t.date().isoformat(), []).append((w["surf"]["min"], w["surf"]["max"]))
            out["spots"][s["name"]] = {"id": sid, "days": [[d, max(a for a, _ in v), max(b for _, b in v)] for d, v in sorted(days.items())]}
            print(s["name"], len(days), "dagen", out["spots"][s["name"]]["days"][:2])
            time.sleep(1)
    p = ROOT / "data" / "surfline"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{today.isoformat()}-api.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
