#!/usr/bin/env python3
"""Endless Waves Alerts - analyse.

Toetst de voorspelling (ECMWF en GFS, via Open-Meteo) aan de spotcriteria en zoekt
per regio reeksen goede dagen. Per regio bepaalt het blok 'alert' in config/spots.json
wanneer een reeks een melding waard is.

Invoer : data/latest.json, config/spots.json, state/alerted.json
Uitvoer: out/alerts.json   - meldingen (nieuw / zekerder / vervallen) + alle reeksen
         out/report.html   - verslag (basis voor het Claude-verslag)
         out/ntfy.txt      - titel en tekst voor de pushmelding (leeg = geen melding)
         docs/data.json    - data voor de web-app (GitHub Pages)
         state/alerted.json

Goede dag (trip-regio's, gelijk aan Endless Waves):
  >= 2 ochtenduren (07-11 lokaal, binnen daglicht) waarin golfrichting in de swellbogen,
  Tp >= 10 s (per spot aan te passen), Hs binnen bereik, en wind offshore (+22,5 graden
  marge, <= 22 kn, windstoten <= 28 kn) of windstil (<= 6 kn).
Thuisspot (Wijk aan Zee): hele daglichtperiode, >= 2 goede uren = goede sessie.
"""
import datetime as dt
import html
import json
import math
import pathlib
import sys

import tzfix
from settings import export as settings_export

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "spots.json").read_text())
D = CFG["defaults"]
# Modelketens (golf + wind). EWAM (DWD, ±5 km, Europa) rekent maar ±3 dagen vooruit; daarna alleen ECMWF en GFS.
PAIRS = [("ecmwf_wam025", "ecmwf_ifs025", "ECMWF"), ("ncep_gfswave025", "gfs_seamless", "GFS"),
         ("dwd_ewam", "icon_seamless", "EWAM")]
LABELS = [p[2] for p in PAIRS]


def _load_verify():
    p = ROOT / "state" / "verify.json"
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return {}


VERIFY = _load_verify()


def weight(reg, lab, lead):
    """Gewicht van een model op deze looptijd (uit verify.py, gemeten bij de thuisspot). Alleen voor de thuisspot:
    de boei ligt daar; voor reisspots weten we niet welk model beter is, dus gelijke gewichten."""
    if not reg or reg["alert"].get("mode") != "home":
        return 1.0
    b = "0-1" if lead <= 0 else "1-2" if lead == 1 else "2-4" if lead <= 3 else "4-7" if lead <= 6 else "7+"
    return ((VERIFY.get("weights") or {}).get(b) or {}).get(lab, 1.0)


def combine(scores, goods, lead, reg, strict=None):
    """Eén dagoordeel uit de modellen. scores/goods: {model: graad 0-4 / goed?}.
    v = gewogen gemiddelde graad (naar beneden afgerond); p = gewogen aandeel modellen dat 'goed' zegt.
    Telt mee (dag 0-7): p >= 0,5. Met twee gelijke modellen is dat 'één van de twee' (zoals vóór 16 nov);
    met drie modellen 'twee van de drie'. Vanaf dag 8: alle modellen goed; heeft maar één model nog data,
    dan ook de strenge variant."""
    if not scores:
        return None, 0.0, False
    w = {m: weight(reg, m, lead) for m in scores}
    tw = sum(w.values())
    v = int(sum(w[m] * scores[m] for m in scores) / tw + 1e-9)
    p = sum(w[m] for m in scores if goods.get(m)) / tw
    if lead < D.get("long_range_from_day", 8):
        counts = p >= 0.5 - 1e-9
    elif len(scores) >= 2:
        counts = all(goods.get(m) for m in scores)
    else:
        counts = all(goods.get(m) and (strict or {}).get(m) for m in scores)
    return v, round(p, 2), counts
TIERS = ["kans", "waarschijnlijk", "bevestigd"]
DAYS_NL = ["ma", "di", "wo", "do", "vr", "za", "zo"]
MONTHS_NL = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]


# ---------------------------------------------------------------- hulpfuncties
def angdiff(a, b):
    d = abs(a - b) % 360
    return 360 - d if d > 180 else d


def in_arcs(x, arcs, margin=0.0):
    return x is not None and any(angdiff(x, c) <= h + margin for c, h in arcs)


def compass(deg):
    if deg is None:
        return "?"
    pts = ["N", "NNO", "NO", "ONO", "O", "OZO", "ZO", "ZZO", "Z", "ZZW", "ZW", "WZW", "W", "WNW", "NW", "NNW"]
    return pts[int((deg % 360) / 22.5 + 0.5) % 16]



def surf_height(hs, tp, wdir, spot, size=True):
    """Geschatte golfhoogte op de spot (m, brekerhoogte zoals Surfline die ongeveer toont).
    1. Komar & Gaughan: Hb = 0,39 * g^0,2 * (T * H0^2)^0,4 -> lange periode breekt groter.
    2. Richting: hoe verder de swell van de dichtstbijzijnde swellboog van de spot afwijkt, hoe kleiner
       (wortel van de cosinus van de afwijking buiten 15 graden).
    3. Beschutting: vaste factor per spot ('exposure', standaard 1,0), plus een algemene schaal ('surf_scale').
    Een benadering zonder bodemkaart; bij te stellen per spot met de Surfline-vergelijking en sessies."""
    if hs is None or tp is None:
        return None
    hb = 0.39 * 9.81 ** 0.2 * (max(tp, 1) * hs * hs) ** 0.4
    if wdir is not None and spot.get("swell"):
        d = min(angdiff(wdir, c) for c, _ in spot["swell"])
        f = math.sqrt(max(0.05, math.cos(math.radians(min(max(d - 15, 0), 90)))))
        # Van het land af: vergelijk met de richting waar het strand naartoe kijkt ('facing', zeewaarts).
        # Golf van opzij of van achter het strand (meer dan 90 graden van 'facing') bereikt de spot nauwelijks;
        # vanaf 110 graden niets meer (loopt van de kust weg) -> 0 m -> "Flat" in de app.
        fa = spot.get("facing", spot["swell"][0][0])
        a = angdiff(wdir, fa)
        if a >= 110:
            return 0.0
        if a > 90:
            f *= (110 - a) / 20
    else:
        f = 1.0
    h = hb * f * spot.get("exposure", 1.0) * D.get("surf_scale", 0.85)
    return size_corr(h) if size else h


def size_corr(h):
    """Grootte-correctie (fit op Surfline 11 nov): grote dagen groeien sneller dan Komar-Gaughan aangeeft.
    Eén keer toepassen op de totale hoogte, niet per golfcomponent."""
    piv, ex = D.get("surf_pivot", 1.2), D.get("surf_size_exp", 1.0)
    return piv * (h / piv) ** ex if h and h > 0 else 0.0



def _med(j, var):
    v = sorted(x for x in ((j or {}).get("hourly") or {}).get(var) or [] if x is not None)
    return v[len(v) // 2] if v else None


def marine_for(data, spot, model):
    """Golfdata van het punt bij de spot, maar alleen als dat punt echt op zee ligt.
    Een rastercel die half op land valt geeft 0 m of gedempte golven (gezien bij Cap Ferret, Truc Vert, Cavaliers):
    dan het regiopunt. Grens: mediane Hs minstens 75 % van het regiopunt en een periode boven 0."""
    reg = (data.get("marine") or {}).get(model)
    m = ((data.get("marine_spot") or {}).get(spot["name"]) or {}).get(model)
    if not m or not (m.get("hourly") or {}).get("wave_height"):
        return reg
    hs_s, hs_r = _med(m, "wave_height"), _med(reg, "wave_height")
    per = _med(m, "wave_peak_period") or _med(m, "wave_period")
    if not hs_s or not per or (hs_r and hs_s < 0.75 * hs_r):
        m = reg
    return with_partitions(data, spot, model, m)


_PART_CACHE = {}


def with_partitions(data, spot, model, m):
    """ECMWF levert bij Open-Meteo alleen de totale golf. Staat er tegelijk aflandige windzee en een swell van
    zee, dan wijst de gemiddelde richting naar het land en lijkt de spot vlak (gezien 17 nov, Wijk aan Zee).
    Oplossing: neem de verdeling (swell / tweede swell / windzee met eigen richting en periode) over van een
    model dat die wel levert (DWD EWAM, anders Météo-France), en schaal die zodat de totale energie gelijk
    blijft aan ECMWF. ECMWF bepaalt dus de hoogte, het andere model alleen de verdeling."""
    if not m or m.get("error") or (m.get("hourly") or {}).get("swell_wave_height") and any(
            v is not None for v in m["hourly"]["swell_wave_height"]):
        return m
    donor = (data.get("marine_part") or {}).get(spot["name"])
    if not donor or donor.get("error"):
        return m
    key = (id(m), id(donor))
    if key in _PART_CACHE:
        return _PART_CACHE[key]
    h, dh = m["hourly"], donor["hourly"]
    di = {t: i for i, t in enumerate(dh.get("time") or [])}
    comps = [("swell_wave_height", ("swell_wave_peak_period", "swell_wave_period"), "swell_wave_direction", 1.0),
             ("secondary_swell_wave_height", ("secondary_swell_wave_period",), "secondary_swell_wave_direction", 1.0),
             ("wind_wave_height", ("wind_wave_period",), "wind_wave_direction", 1.2)]  # gem. -> piekperiode
    out = {k: list(v) for k, v in h.items()}
    for kh, kps, kd, pf in comps:
        out[kh], out[kd] = [None] * len(h["time"]), [None] * len(h["time"])
        out[kps[-1] if kh != "swell_wave_height" else "swell_wave_peak_period"] = [None] * len(h["time"])
    for i, t in enumerate(h["time"]):
        j, H = di.get(t), h["wave_height"][i]
        if j is None or not H:
            continue
        parts = []
        for kh, kps, kd, pf in comps:
            v, d = (dh.get(kh) or [None] * (j + 1))[j], (dh.get(kd) or [None] * (j + 1))[j]
            p = next(((dh.get(k) or [None] * (j + 1))[j] for k in kps if (dh.get(k) or [None] * (j + 1))[j]), None)
            if v and d is not None and p:
                parts.append((kh, kps, kd, v, d, p * pf))
        tot = math.sqrt(sum(x[3] ** 2 for x in parts)) if parts else 0
        if tot <= 0:
            continue
        k = H / tot
        for kh, kps, kd, v, d, p in parts:
            out[kh][i], out[kd][i] = round(v * k, 2), d
            out[kps[-1] if kh != "swell_wave_height" else "swell_wave_peak_period"][i] = round(p, 1)
    n = dict(m)
    n["hourly"] = out
    n["_partitions_from"] = donor.get("model")
    _PART_CACHE[key] = n
    return n


def merge_hires_wind(data, hours=None):
    """Vervang de eerste uren wind (ECMWF en GFS) door het fijnmazige model, als dat er is."""
    hours = hours or D.get("hires_wind_hours", 48)
    for name, hj in (data.get("wind_hires") or {}).items():
        hh = hj.get("hourly") or {}
        times = (hh.get("time") or [])[:hours]
        hi = {t: k for k, t in enumerate(times)}
        for wm, wj in ((data.get("wind") or {}).get(name) or {}).items():
            wh = (wj or {}).get("hourly") or {}
            if wj.get("_hires") or not wh.get("time"):
                continue
            for i, t in enumerate(wh["time"]):
                k = hi.get(t)
                if k is None or hh["wind_speed_10m"][k] is None:
                    continue
                for v in ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m"):
                    if v in wh and hh.get(v) and hh[v][k] is not None:
                        wh[v][i] = hh[v][k]
            wj["_hires"] = hj.get("model")
    return data


COMPONENTS = [("swell_wave_height", ("swell_wave_peak_period", "swell_wave_period"), "swell_wave_direction"),
              ("secondary_swell_wave_height", ("secondary_swell_wave_period",), "secondary_swell_wave_direction"),
              ("wind_wave_height", ("wind_wave_peak_period", "wind_wave_period"), "wind_wave_direction")]


def sea_state(mh, i, spot):
    """(hoogte op spot, periode, richting, Hs open zee) voor uur i.
    Per golfcomponent (swell, tweede swell, windzee) de hoogte op de spot; samen via energie (wortel van de
    kwadratensom). Periode en richting = van de component die het meest bijdraagt. Zonder componenten: totaal."""
    def g(k):
        v = mh.get(k)
        return v[i] if v and i < len(v) else None
    hs, tp, wdir = g("wave_height"), g("wave_peak_period"), g("wave_direction")
    if tp is not None and tp <= 0:
        tp = None
    if tp is None and g("wave_period"):
        # GFS (Open-Meteo) levert geen 'wave_peak_period'; zijn 'wave_period' ís de piekperiode
        # (gecontroleerd 15 nov: verhouding tot de ECMWF-piekperiode 0,99-1,02 in alle regio's). Geen omrekening.
        # Levert het model wél piekperiodes (ECMWF) maar ontbreekt dit uur, dan is 'wave_period' de gemiddelde
        # periode en geldt Tp ≈ 1,2 x Tm.
        if "_peak" not in mh:
            mh["_peak"] = any(v for v in mh.get("wave_peak_period") or [])
        tp = g("wave_period") * (1.2 if mh["_peak"] else 1.0)
    if None in (hs, tp, wdir):
        return None
    comps, e = [], 0.0
    for kh, kps, kd in COMPONENTS:
        h, d = g(kh), g(kd)
        p = next((g(k) for k in kps if g(k) is not None), None)
        if h and p and d is not None and h > 0.05:
            comps.append((h, p, d))
            e += h * h
    if not comps:
        return surf_height(hs, tp, wdir, spot), tp, wdir, hs
    if not any(g(k) is not None for k in ("wind_wave_height",)) and hs * hs > e * 1.1:
        # model zonder windzee-component: rest-energie als korte windzee uit de totale richting
        comps.append((math.sqrt(hs * hs - e), min(tp, 6.0), wdir))
    parts = [(surf_height(h, p, d, spot, size=False), p, d) for h, p, d in comps]
    total = size_corr(math.sqrt(sum(x[0] ** 2 for x in parts)))
    dom = max(parts, key=lambda x: x[0])
    return total, dom[1], dom[2], hs



def gust_max(offshore):
    """Maximale windstoot. Bij aflandige wind mogen de stoten hoger zijn: die komen van het land (duinen,
    bebouwing) en maken het water niet onrustig; alleen de take-off wordt lastiger. (17 nov: OZO 4-5 bft met
    stoten tot 31 kn werd afgekeurd, terwijl een Nederlandse surfvoorspeller het een topochtend noemde.)"""
    return D.get("max_gust_offshore_kn", 35) if offshore else D.get("max_gust_kn", 28)

def is_cross(spot, wd, ws):
    """Zijwind (cross-shore) die op deze spot nog prima is, bijv. door beschutting van een pier.
    Telt als 'wind in orde', maar nooit als offshore en niet in de strenge variant."""
    arcs = spot.get("wind_cross")
    return bool(arcs) and in_arcs(wd, arcs, 0) and ws <= spot.get("cross_max_kn", 12)

def surf_range(h):
    """Weergave als bereik, zoals Surfline (die meldt de kleinere en de grotere sets): -20 % tot +20 %."""
    return None if h is None else [round(h * 0.8, 1), round(h * 1.2, 1)]


def hs_range(spot, region):
    """Hoogtebereik op de spot (m), afgetopt op het persoonlijke maximum (niet voor de thuisspot)."""
    lo, hi = spot["hs"]
    cap = CFG["defaults"].get("max_hs_personal")
    if cap and region["alert"].get("mode") != "home":
        hi = min(hi, cap)
    return [lo, hi]


def nl_date(ds):
    d = dt.date.fromisoformat(ds)
    return f"{DAYS_NL[d.weekday()]} {d.day} {MONTHS_NL[d.month - 1]}"


def tier_for(lead):
    t = D.get("tiers", {"bevestigd": 3, "waarschijnlijk": 7})
    return "bevestigd" if lead <= t["bevestigd"] else ("waarschijnlijk" if lead <= t["waarschijnlijk"] else "kans")


def board_for(hs, tp, home=False):
    """Plankadvies uit Dereks quiver op basis van de geschatte golfhoogte op de spot en de periode.
    - Korte periode (< 10 s) = zachtere, vollere golven -> Morris (breed, round tail). Nooit de Morris voor hol.
    - Lange periode = steiler/hol -> Happy Everyday of Bitch Boards HP.
    - Lost 7'2 (Mayhem = shaper Matt Biolos) is met 20½ × 2⅝ (±42 L) een mid-length, geen step-up:
      voor kleine, slappe dagen waar je glijden wilt, niet voor grote golven.
    - Een echte step-up/gun ontbreekt; boven 2,5 m blijft de smalle Bitch Boards HP de beste keuze."""
    if hs is None:
        return None
    tp = tp or 0
    if hs < 0.9 and tp < 9:
        return "Lost 7'2 (mid-length)"
    if hs < (1.3 if home else 1.1) or tp < 8:
        return "Onfire 6'0 (35L)"
    if tp < 10 and hs < 2.4:
        return "Morris 6'4 Waterskate"
    if hs < 2.0:
        return "Channel Islands Happy Everyday 5'11"
    return "Bitch Boards 6'4 HP"


def wetsuit_for(sst, air=None):
    """Wetsuitadvies op watertemperatuur (°C), met een stap dikker bij koude lucht (< 8 °C)."""
    if sst is None:
        return None
    steps = [(24, "boardshort of lycra"), (21, "shorty of 2 mm"), (18, "3/2"), (15, "4/3"),
             (12, "5/4 + booties"), (-99, "5/4 of 6/5 + booties, handschoenen en cap")]
    i = next(k for k, (t, _) in enumerate(steps) if sst >= t)
    if air is not None and air < 8 and i < len(steps) - 1:
        i += 1
    return steps[i][1]


def daylight(wind):
    """{datum: (zonsopkomst-uur, zonsondergang-uur)} in lokale tijd."""
    out = {}
    d = (wind or {}).get("daily") or {}
    for day, sr, ss in zip(d.get("time", []), d.get("sunrise", []), d.get("sunset", [])):
        if sr and ss:
            fl = D.get("first_light_min", 30) / 60  # surfen kan al bij het eerste licht, tot het laatste licht
            out[day] = (int(sr[11:13]) + int(sr[14:16]) / 60 - fl, int(ss[11:13]) + int(ss[14:16]) / 60 + fl)
    return out


# ---------------------------------------------------------------- per spot
def evaluate_spot(spot, region, marine, wind, strict):
    if not marine or marine.get("error") or not wind or wind.get("error"):
        return {}
    home = region["alert"].get("mode") == "home"
    st = {**D["strict"], **spot.get("strict", {})}
    tp_min = st["tp_min"] if strict else spot.get("tp_min", D["tp_min"])
    need = st["min_good_hours"] if strict else D["min_good_hours"]
    glassy = st["glassy_kn"] if strict else spot.get("glassy_kn", D["glassy_kn"])
    powerful = spot.get("powerful", D["powerful"])
    hs_lo, hs_hi = hs_range(spot, region)
    mh, wh = marine["hourly"], wind["hourly"]
    widx = {t: i for i, t in enumerate(wh["time"])}
    gusts = wh.get("wind_gusts_10m") or [None] * len(wh["time"])
    light = daylight(wind) if D.get("daylight_only", True) else {}

    days = {}
    for i, t in enumerate(mh["time"]):
        day, hr = t[:10], int(t[11:13])
        if day in light:
            sr, ss = light[day]
            if hr + 0.5 < sr or hr > ss - 0.5:
                continue  # niet in daglicht
        elif home:
            if hr < 7 or hr > 18:
                continue
        if not home and hr not in D["morning_hours"]:
            continue
        rec = days.setdefault(day, {"good": [], "valid": 0, "powerful": False, "rows": []})
        j = widx.get(t)
        st = sea_state(mh, i, spot)
        if st is None or j is None or wh["wind_speed_10m"][j] is None:
            continue
        ws, wd, gu = wh["wind_speed_10m"][j], wh["wind_direction_10m"][j], gusts[j]
        rec["valid"] += 1
        hs, tp, wdir, off = st  # hs = op de spot, off = open zee; tp/wdir van de dominante component
        dir_ok, tp_ok, hs_ok = in_arcs(wdir, spot["swell"]), tp >= tp_min, hs_lo <= hs <= hs_hi
        swell_ok = dir_ok and tp_ok and hs_ok
        offshore = in_arcs(wd, spot["wind"], D["wind_margin_deg"]) and ws <= D.get("max_offshore_kn", 99)
        cross = not strict and is_cross(spot, wd, ws)
        wind_ok = (ws <= glassy or offshore or cross) and (gu is None or gu <= gust_max(offshore))
        ok = swell_ok and wind_ok
        pts = int(dir_ok) + int(tp_ok) + int(hs_ok) + int(wind_ok)  # 0-4 voorwaarden gehaald
        rec["rows"].append({"h": hr, "hs": hs, "off": off, "tp": tp, "dir": wdir, "ws": ws, "wd": wd, "gu": gu, "ok": ok, "pts": pts})
        if ok:
            rec["good"].append(hr)
            if hs >= powerful["hs_min"] and tp >= powerful["tp_min"]:  # kracht: hoogte op de spot (sinds 10 nov)
                rec["powerful"] = True
    out = {}
    for day, r in days.items():
        if r["valid"] < (3 if not home else 4):
            continue  # te weinig data (bijv. voorbij de modelhorizon)
        rows = r["rows"]
        pick = [x for x in rows if x["ok"]] or rows
        best = max(pick, key=lambda x: (x["hs"], x["tp"]))  # grootste (goede) uur op de spot
        win = f"{min(r['good']):02d}–{max(r['good']) + 1:02d} u" if r["good"] else None
        good = len(r["good"]) >= need
        # Conditiegraad 0-4: 0 slecht · 1 matig · 2 redelijk · 3 goed · 4 top (goed + krachtig; streng komt in de regio-stap)
        if good:
            score = 4 if r["powerful"] else 3
        else:
            p = max(x["pts"] for x in rows)
            score = 2 if (r["good"] or p == 4) else (1 if p == 3 else 0)
        out[day] = {"good": good, "score": score, "hours": len(r["good"]), "powerful": r["powerful"],
                    "window": win, "hs": round(best["hs"], 1), "hs_off": round(best["off"], 1),
                    "surf": surf_range(best["hs"]), "tp": round(best["tp"]), "dir": compass(best["dir"]),
                    "ws": round(best["ws"]), "wd": compass(best["wd"]),
                    "gu": None if best["gu"] is None else round(best["gu"])}
    return out


# ---------------------------------------------------------------- per regio
def analyse_region(reg, data):
    """{datum: {model: {good, strict, powerful, spots, best, detail}}}"""
    res = {}
    for mm, wm, label in PAIRS:
        for strict in (False, True):
            for s in reg["spots"]:
                marine = marine_for(data, s, mm)
                wind = ((data.get("wind") or {}).get(s["name"]) or {}).get(wm)
                for day, e in evaluate_spot(s, reg, marine, wind, strict).items():
                    d = res.setdefault(day, {}).setdefault(label, {"good": False, "strict": False, "powerful": False,
                                                                  "spots": [], "detail": {}})
                    if strict:
                        d["strict"] = d["strict"] or e["good"]
                        d.setdefault("strict_spots", {})[s["name"]] = e["good"]
                        continue
                    d["detail"][s["name"]] = e
                    if e["good"]:
                        d["good"] = True
                        d["spots"].append(s["name"])
                        d["powerful"] = d["powerful"] or e["powerful"]
    for day, models in res.items():
        for m in models.values():
            m["score"] = max((v["score"] for v in m["detail"].values()), default=0)
            if m["good"] and m["strict"]:
                m["score"] = 4
            cand = [m["detail"][s] for s in m["spots"]] or list(m["detail"].values())
            m["best"] = max(cand, key=lambda x: (x["good"], x["hs"])) if cand else None
            if m["best"]:
                m["best"] = {**m["best"], "spot": next(k for k, v in m["detail"].items() if v is m["best"])}
    return res


def day_counts(models, lead, reg=None):
    """Telt deze dag mee in een reeks? Zie combine(); strenger vanaf long_range_from_day."""
    if not models:
        return False, "geen data"
    goods = [m for m, v in models.items() if v["good"]]
    _, p, ok = combine({m: v.get("score", 0) for m, v in models.items()}, {m: v["good"] for m, v in models.items()},
                       lead, reg, {m: v["strict"] for m, v in models.items()})
    if len(models) == 1 and ok:
        return ok, "alleen " + next(iter(models)) + " (streng)"
    return ok, (f"{len(goods)} van {len(models)} modellen" if goods else "")


def find_runs(reg, days, today):
    a = reg["alert"]
    seq, cur, prev = [], [], None
    for ds in sorted(days):
        d = dt.date.fromisoformat(ds)
        if d < today:
            continue
        ok, _ = day_counts(days[ds], (d - today).days, reg)
        if ok and (prev is None or (d - prev).days == 1) and cur:
            cur.append(ds)
        elif ok:
            if cur:
                seq.append(cur)
            cur = [ds]
        else:
            if cur:
                seq.append(cur)
            cur = []
        prev = d
    if cur:
        seq.append(cur)
    runs = []
    for r in seq:
        if len(r) < a.get("run_min_days", D["run_min_days"]):
            continue
        lead = (dt.date.fromisoformat(r[0]) - today).days
        md = [days[ds] for ds in r]
        agree = sum(1 for m in md if len(m) >= 2 and all(v["good"] for v in m.values()))
        strict = sum(1 for m in md if any(v["strict"] for v in m.values()))
        powerful = sum(1 for m in md if any(v["powerful"] for v in m.values()))
        sp_or_pw = sum(1 for m in md if any(v["strict"] or v["powerful"] for v in m.values()))
        reasons = []
        if agree < a.get("min_agree_days", 0):
            reasons.append(f"modellen eens op {agree} van minimaal {a['min_agree_days']} dagen")
        if strict < a.get("min_strict_days", 0):
            reasons.append(f"{strict} strenge dagen (minimaal {a['min_strict_days']})")
        if powerful < a.get("min_powerful_days", 0):
            reasons.append(f"{powerful} krachtige dagen (minimaal {a['min_powerful_days']})")
        if sp_or_pw < a.get("min_strict_or_powerful_days", 0):
            reasons.append(f"{sp_or_pw} strenge of krachtige dagen (minimaal {a['min_strict_or_powerful_days']})")
        if a.get("enabled", True) is False:
            reasons.append("alerts voor deze regio staan uit (tab Instellingen)")
        if "max_lead_days" in a and lead > a["max_lead_days"]:
            reasons.append(f"begint over {lead} dagen (thuisspot: max {a['max_lead_days']})")
        spots = sorted({s for m in md for v in m.values() for s in v["spots"]})
        runs.append({"region": reg["id"], "region_name": reg["name"], "country": reg["country"],
                     "mode": a.get("mode", "trip"), "start": r[0], "end": r[-1], "days": len(r), "lead_days": lead,
                     "tier": tier_for(lead), "models_agree_days": agree, "strict_days": strict,
                     "powerful_days": powerful, "spots": spots, "dates": r,
                     "qualifies": not reasons, "below_threshold": reasons})
    return runs


def overlap(a, b):
    return len(set(a["dates"]) & set(b.get("dates", [])))


# ---------------------------------------------------------------- hoofdprogramma
def main():
    latest = json.loads((ROOT / "data" / "latest.json").read_text())
    _tz = {r["id"]: r.get("tz") for r in CFG["regions"]}
    for _rid, _rd in (latest.get("regions") or {}).items():
        tzfix.localize_region(_rd, _tz.get(_rid))
        merge_hires_wind(_rd)
    try:
        buoy_bias(latest)
    except Exception as e:  # noqa: BLE001 - metingen zijn een extraatje
        print("boei: overgeslagen:", e)
    state_p = ROOT / "state" / "alerted.json"
    state = json.loads(state_p.read_text()) if state_p.exists() else {"events": []}
    today = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()

    all_runs, per_region = [], {}
    for reg in CFG["regions"]:
        data = latest["regions"].get(reg["id"])
        if not data:
            continue
        per_region[reg["id"]] = analyse_region(reg, data)
        all_runs += find_runs(reg, per_region[reg["id"]], today)
    alert_runs = [r for r in all_runs if r["qualifies"]]

    # Vergelijk met eerder gemeld: zelfde regio en overlap (>= 1 dag thuisspot, >= 2 dagen trip) = zelfde reeks.
    def same(r, e):
        return e["region"] == r["region"] and overlap(r, e) >= (1 if r["mode"] == "home" else 2)

    new, upgraded = [], []
    events = [e for e in state["events"] if dt.date.fromisoformat(e["end"]) >= today and not e.get("cancelled")]
    for run in alert_runs:
        match = next((e for e in events if same(run, e)), None)
        if match is None:
            new.append(run)
            events.append({**run, "first_alert": today.isoformat(), "last_tier": run["tier"]})
            continue
        if TIERS.index(run["tier"]) > TIERS.index(match["last_tier"]):
            upgraded.append({**run, "previous_tier": match["last_tier"]})
            match["last_tier"] = run["tier"]
        match.update({k: run[k] for k in ("start", "end", "dates", "days")})
    cancelled = []
    for e in events:
        if not any(same(r, e) for r in alert_runs) and dt.date.fromisoformat(e["start"]) >= today:
            e["cancelled"] = today.isoformat()
            cancelled.append(e)
    state["events"] = [e for e in events if not e.get("cancelled")]
    state_p.parent.mkdir(exist_ok=True)
    state_p.write_text(json.dumps(state, indent=1, ensure_ascii=False))

    alerts = {"generated": today.isoformat(), "fetched_at": latest.get("fetched_at"),
              "notify": bool(new or upgraded or cancelled), "new": new, "upgraded": upgraded,
              "cancelled": cancelled, "all_runs": all_runs, "problems": latest.get("problems", [])}
    (ROOT / "out").mkdir(exist_ok=True)
    (ROOT / "out" / "alerts.json").write_text(json.dumps(alerts, indent=1, ensure_ascii=False))
    (ROOT / "out" / "ntfy.txt").write_text(ntfy_text(alerts))
    (ROOT / "out" / "report.html").write_text(render(alerts, per_region, today))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data.json").write_text(json.dumps(app_data(alerts, per_region, today, latest), ensure_ascii=False,
                                                        separators=(",", ":")))
    print(f"reeksen: {len(all_runs)} (boven drempel {len(alert_runs)}), nieuw: {len(new)}, "
          f"zekerder: {len(upgraded)}, vervallen: {len(cancelled)}")


# ---------------------------------------------------------------- uitvoer
def run_line(r):
    return (f"{r['region_name']}: {nl_date(r['start'])} – {nl_date(r['end'])} ({r['days']} d, {r['tier']}, "
            f"over {r['lead_days']} d)")


def ntfy_text(a):
    """Eerste regel = titel, rest = tekst. Leeg als er niets te melden is."""
    if not a["notify"]:
        return ""
    lines = [f"+ {run_line(r)}" for r in a["new"]]
    lines += [f"↑ {run_line(r)} (was {r['previous_tier']})" for r in a["upgraded"]]
    lines += [f"× vervallen: {c['region_name']} {nl_date(c['start'])}" for c in a["cancelled"]]
    items = a["new"] + a["upgraded"]
    if len(items) == 1:
        title = f"Surf: {items[0]['region_name']} ({items[0]['tier']})"
    elif items:
        title = f"Surf: {len(items)} meldingen – " + ", ".join(sorted({r['region_name'].split(' (')[0] for r in items}))
    else:
        title = "Surf: eerdere melding vervallen"
    return title + "\n" + "\n".join(lines)


def combined_score(models, lead=0, reg=None):
    """Eén graad per dag voor het startscherm: gewogen gemiddelde van de modellen, naar beneden afgerond.
    disagree = modellen verschillen 2 of meer graden."""
    sc = {m: v.get("score", 0) for m, v in models.items()}
    if not sc:
        return None
    v, p, _ = combine(sc, {m: v["good"] for m, v in models.items()}, lead, reg)
    return {"v": v, "p": p, "disagree": max(sc.values()) - min(sc.values()) >= 2, "n": len(sc)}


def combined_hs(models):
    """Golfhoogte (Hs, m) van de beste spot, gemiddeld over de modellen."""
    hs = [v["best"]["hs"] for v in models.values() if v.get("best")]
    return round(sum(hs) / len(hs), 1) if hs else None


TIDE_PREF = {"low": (0.0, 0.35), "low-mid": (0.0, 0.6), "mid": (0.25, 0.75), "mid-high": (0.4, 1.0),
             "high": (0.65, 1.0), "not-high": (0.0, 0.8), "all": (0.0, 1.0)}
TIDE_NL = {"low": "laag", "low-mid": "laag tot half", "mid": "half", "mid-high": "half tot hoog", "high": "hoog", "not-high": "laag tot half-hoog", "all": "alle getijden"}



def hourly_for(spot, region, data, day, tinfo):
    """Uurdetail 06-20 u voor één dag, per model: hoogte op de spot, periode/richting, componenten op open zee,
    wind/stoten (offshore?), graad per uur en getij. Compact, voor de uurstrook in de app."""
    home = region["alert"].get("mode") == "home"
    tp_min = spot.get("tp_min", D["tp_min"])
    glassy = spot.get("glassy_kn", D["glassy_kn"])
    powerful = spot.get("powerful", D["powerful"])
    hs_lo, hs_hi = hs_range(spot, region)
    raw = (data.get("tide") or {}).get(spot["name"]) or {}
    th = raw.get("hourly") or {}
    tlev = dict(zip(th.get("time") or [], th.get("sea_level_height_msl") or []))
    out = {"tide": [], "models": {}}
    for h in range(6, 21):
        t = f"{day}T{h:02d}:00"
        ti = tinfo.get(t)
        lv = tlev.get(t)
        out["tide"].append([h, None if lv is None else round(lv, 2), ti[0] if ti else None, bool(ti and ti[1])])
    for mm, wm, lab in PAIRS:
        marine = marine_for(data, spot, mm)
        wind = ((data.get("wind") or {}).get(spot["name"]) or {}).get(wm)
        if not marine or marine.get("error") or not wind or wind.get("error"):
            continue
        mh, wh = marine["hourly"], wind["hourly"]
        midx = {t: i for i, t in enumerate(mh["time"])}
        widx = {t: i for i, t in enumerate(wh["time"])}
        gusts = wh.get("wind_gusts_10m") or [None] * len(wh["time"])
        rows = []
        for h in range(6, 21):
            t = f"{day}T{h:02d}:00"
            i, j = midx.get(t), widx.get(t)
            stt = sea_state(mh, i, spot) if i is not None else None
            if stt is None or j is None or wh["wind_speed_10m"][j] is None:
                rows.append(None)
                continue
            hs, tp, wdir, off = stt
            ws, wd, gu = wh["wind_speed_10m"][j], wh["wind_direction_10m"][j], gusts[j]
            dir_ok, tp_ok, hs_ok = in_arcs(wdir, spot["swell"]), tp >= tp_min, hs_lo <= hs <= hs_hi
            offshore = in_arcs(wd, spot["wind"], D["wind_margin_deg"]) and ws <= D.get("max_offshore_kn", 99)
            cross = is_cross(spot, wd, ws)
            wind_ok = (ws <= glassy or offshore or cross) and (gu is None or gu <= gust_max(offshore))
            pts = int(dir_ok) + int(tp_ok) + int(hs_ok) + int(wind_ok)
            if pts == 4:
                g = 4 if (hs >= powerful["hs_min"] and tp >= powerful["tp_min"]) else 3
            else:
                g = 2 if pts == 3 and wind_ok else (1 if pts == 3 else 0)
            comps = []
            for kh, kps, kd in COMPONENTS:
                v = (mh.get(kh) or [None] * (i + 1))[i]
                pp = next(((mh.get(k) or [None] * (i + 1))[i] for k in kps if (mh.get(k) or [None] * (i + 1))[i] is not None), None)
                dd = (mh.get(kd) or [None] * (i + 1))[i]
                if v and v >= 0.1 and pp and dd is not None:
                    comps.append([round(v, 1), round(pp), round(dd), kh.split("_")[0]])
            rows.append({"s": round(hs, 2), "tp": round(tp), "d": round(wdir), "off": round(off, 1),
                         "c": comps, "ws": round(ws), "gu": None if gu is None else round(gu), "wd": round(wd),
                         "on": "off" if offshore else ("glassy" if ws <= glassy else ("cross" if cross else "on")), "g": g,
                         })
        if any(rows):
            out["models"][lab] = rows
    return out


PARTS = [(7, 10), (11, 14), (15, 18)]  # ochtend, middag, eind van de dag


def parts_and_tide(hourly, data, spot, day):
    """Drie dagdelen (graad, wind) zoals de Surfline-favorieten, plus het getij per uur (0-23 u)."""
    parts = []
    models = list((hourly or {}).get("models", {}).values())
    for a, b in PARTS:
        gs, wsel = [], None
        for rows in models:
            sel = [r for k, r in enumerate(rows) if r and a <= 6 + k <= b]
            if sel:
                gs.append(sum(r["g"] for r in sel) / len(sel))
                if wsel is None:
                    wsel = sel  # wind uit het eerste model dat dit dagdeel dekt
        if not gs or not wsel:
            parts.append(None)
            continue
        ws = [r["ws"] for r in wsel]
        on = [r["on"] for r in wsel]
        wx = sum(math.sin(math.radians(r["wd"])) for r in wsel)
        wy = sum(math.cos(math.radians(r["wd"])) for r in wsel)
        parts.append([int(sum(gs) / len(gs) + 0.5), round(math.degrees(math.atan2(wx, wy)) % 360),
                      round(sum(ws) / len(ws)), max(set(on), key=on.count)])
    th = ((data.get("tide") or {}).get(spot["name"]) or {}).get("hourly") or {}
    lv = dict(zip(th.get("time") or [], th.get("sea_level_height_msl") or []))
    tl = [lv.get(f"{day}T{h:02d}:00") for h in range(24)]
    return parts, ([None if v is None else round(v, 2) for v in tl] if any(v is not None for v in tl) else None)


# ---------- metingen (boei Rijkswaterstaat) bij de thuisspot ----------
BUOY = None


BIAS_MIN_OBS = 0.5


def buoy_bias(latest):
    """Vergelijk de golfhoogte op open zee (model) met de boei bij de thuisspot en corrigeer het model.

    Per dag en per model: mediaan van boei-Hm0 / model-Hs over de gemeten uren (06-21 u) met minstens
    BIAS_MIN_OBS (0,5 m) op de boei, minstens 3 uren per dag. Kleine golven tellen niet mee (sinds 28 nov): daar
    geven de modellen 2-3x te veel (aflandige windzee verder uit de kust) en dat trok de factor omlaag, waardoor
    surfbare dagen 10-15 % te klein werden.
    Correctie = mediaan van de laatste 14 dagen, pas vanaf 3 dagen, begrensd op 0,85-1,15.
    Alleen voor de thuisspot (de boei ligt 6 km uit de kust); spotomrekening en wind blijven ongemoeid.
    Uitkomst in state/buoy_bias.json en in de app."""
    global BUOY
    bp = ROOT / "data" / "buoy" / "latest.json"
    home = next((r for r in CFG["regions"] if r["alert"].get("mode") == "home"), None)
    if not bp.exists() or not home:
        return
    b = json.loads(bp.read_text())
    hm = {t: v / 100 for t, v in (b["series"].get("Hm0") or {}).get("data", []) if v and 0 < v < 2000}
    hourly = {t: v for t, v in hm.items() if t.endswith(":00")}
    op = ROOT / "state" / "obs.json"
    spot = home["spots"][0]
    land = set()
    if op.exists():  # schone uurgemiddelden (buoy.py), ook voor uren buiten de laatste 36 uur
        oh = json.loads(op.read_text())["hours"]
        hourly.update({t: r["hs"] for t, r in oh.items() if r.get("hs") is not None})
        # golven van het land af (gemeten richting > 90 graden van de strandrichting): het modelpunt verder op zee
        # ziet dan veel meer aflandige windzee dan de boei; voor surfen telt dat niet (28 nov)
        land = {t for t, r in oh.items() if r.get("dir") is not None and angdiff(r["dir"], spot.get("facing", 285)) > 90}
    st_p = ROOT / "state" / "buoy_bias.json"
    st = json.loads(st_p.read_text()) if st_p.exists() else {"days": {}}
    rd = (latest.get("regions") or {}).get(home["id"]) or {}
    for mm, wm, lab in PAIRS:
        mj = marine_for(rd, spot, mm)
        if not mj or mj.get("error"):
            continue
        h = mj["hourly"]
        by_day = {}
        for t, v in zip(h["time"], h["wave_height"]):
            if v and t in hourly and 6 <= int(t[11:13]) <= 21 and v > 0.2 and hourly[t] >= BIAS_MIN_OBS and t not in land:
                by_day.setdefault(t[:10], []).append(hourly[t] / v)
        for day, rs in by_day.items():
            if len(rs) >= 3:
                rs.sort()
                st["days"].setdefault(day, {})[lab] = round(rs[len(rs) // 2], 3)
    keep = sorted(st["days"])[-30:]
    st["days"] = {k: st["days"][k] for k in keep}
    fac = {}
    for lab in LABELS:
        rs = sorted(st["days"][k][lab] for k in keep[-14:] if lab in st["days"][k])
        if len(rs) >= 3:
            fac[lab] = round(min(1.15, max(0.85, rs[len(rs) // 2])), 3)
    st["factor"], st["n_days"], st["rule"] = fac, len(keep), f"boei >= {BIAS_MIN_OBS} m, golven niet van het land"
    st_p.parent.mkdir(exist_ok=True)
    st_p.write_text(json.dumps(st, indent=1))
    # toepassen op de golfhoogtes van de thuisregio (open zee, alle componenten)
    for mm, wm, lab in PAIRS:
        f = fac.get(lab)
        if not f:
            continue
        for src in [(rd.get("marine") or {}).get(mm)] + [m.get(mm) for m in (rd.get("marine_spot") or {}).values()]:
            if not src or src.get("_bias"):
                continue
            for k in ("wave_height", "swell_wave_height", "wind_wave_height", "secondary_swell_wave_height"):
                arr = (src.get("hourly") or {}).get(k)
                if arr:
                    src["hourly"][k] = [None if x is None else x * f for x in arr]
            src["_bias"] = f
    last = {}
    for g in ("Hm0", "Tm02", "Th0", "WINDSHD", "WINDRTG"):
        dd = (b["series"].get(g) or {}).get("data") or []
        if dd:
            last[g] = dd[-1]
    today = dt.date.today().isoformat()
    BUOY = {"station": (b["series"].get("Hm0") or {}).get("naam"), "km": (b["series"].get("Hm0") or {}).get("km"),
            "fetched_at": b.get("fetched_at"), "spot": spot["name"],
            "last": {"t": (last.get("Hm0") or [None])[0], "hs": round(last["Hm0"][1] / 100, 2) if "Hm0" in last else None,
                     "tm": last.get("Tm02", [None, None])[1], "dir": last.get("Th0", [None, None])[1]},
            "today": {t[11:13]: round(v, 2) for t, v in hourly.items() if t.startswith(today)},
            "wind_station": (b["series"].get("WINDSHD") or {}).get("station"),
            "wind": {"kn": round(last["WINDSHD"][1] * 1.944) if "WINDSHD" in last else None,
                     "dir": last.get("WINDRTG", [None, None])[1], "t": (last.get("WINDSHD") or [None])[0]},
            "wind_today": {t[11:13]: [round(v * 1.944), dict((b["series"].get("WINDRTG") or {}).get("data") or []).get(t)]
                           for t, v in (b["series"].get("WINDSHD") or {}).get("data") or [] if t.startswith(today) and t.endswith(":00")},
            "factor": fac, "n_days": len(keep), "verify": VERIFY or None}

def tide_series(tj):
    """Uurwaarden zeespiegel -> {tijd: (fractie 0=laag..1=hoog, opkomend)} en per dag de hoog- en laagwatertijden."""
    h = (tj or {}).get("hourly") or {}
    t, v = h.get("time") or [], h.get("sea_level_height_msl") or []
    pts = [(a, b) for a, b in zip(t, v) if b is not None]
    if len(pts) < 30:
        return {}, {}
    ext = []  # (index, 'HW'|'LW')
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1][1], pts[i][1], pts[i + 1][1]
        if b >= a and b > c:
            ext.append((i, "HW"))
        elif b <= a and b < c:
            ext.append((i, "LW"))
    # rimpels wegfilteren: twee opeenvolgende uitersten die minder dan 8 cm schelen (dubbel hoog/laag water,
    # modelruis) zijn geen echt getij; zonder dit filter krijg je twee labels op een uur afstand.
    k = 0
    while k < len(ext) - 1:
        if abs(pts[ext[k][0]][1] - pts[ext[k + 1][0]][1]) < 0.08:
            del ext[k:k + 2]
            k = max(k - 1, 0)
        else:
            k += 1
    info, days = {}, {}
    for k in range(len(ext) - 1):
        i0, i1 = ext[k][0], ext[k + 1][0]
        lo, hi = sorted((pts[i0][1], pts[i1][1]))
        for i in range(i0, i1 + 1):
            frac = 0.5 if hi - lo < 0.05 else (pts[i][1] - lo) / (hi - lo)
            info[pts[i][0]] = (round(frac, 2), ext[k + 1][1] == "HW")
    for i, kind in ext:
        days.setdefault(pts[i][0][:10], []).append({"t": pts[i][0][11:16], "k": kind, "h": round(pts[i][1], 2)})
    return info, days


def tide_label(frac, rising):
    stand = "laag" if frac < 0.25 else ("hoog" if frac > 0.75 else "half")
    return f"{'opkomend' if rising else 'afgaand'}, {stand} tij" if stand == "half" else f"{stand} water"


def best_time(spot, region, marine, wind, tinfo, day):
    """Beste moment van de dag: alle daglichturen, getoetst op swell, periode, hoogte, wind en getij."""
    if not marine or marine.get("error") or not wind or wind.get("error"):
        return None
    home = region["alert"].get("mode") == "home"
    mh, wh = marine["hourly"], wind["hourly"]
    widx = {t: i for i, t in enumerate(wh["time"])}
    gusts = wh.get("wind_gusts_10m") or [None] * len(wh["time"])
    light = daylight(wind).get(day)
    lo_t, hi_t = TIDE_PREF.get(spot.get("tide", "all"), (0, 1))
    hs_lo, hs_hi = hs_range(spot, region)
    tp_min = spot.get("tp_min", D["tp_min"])
    glassy = spot.get("glassy_kn", D["glassy_kn"])
    hours = []
    for i, t in enumerate(mh["time"]):
        if not t.startswith(day):
            continue
        hr = int(t[11:13])
        if light and (hr + 0.5 < light[0] or hr > light[1] - 0.5):
            continue
        j = widx.get(t)
        st = sea_state(mh, i, spot)
        if st is None or j is None or wh["wind_speed_10m"][j] is None:
            continue
        ws, wd, gu = wh["wind_speed_10m"][j], wh["wind_direction_10m"][j], gusts[j]
        hs, tp, wdir, off = st
        offshore = in_arcs(wd, spot["wind"], D["wind_margin_deg"]) and ws <= D.get("max_offshore_kn", 99)
        ok = (in_arcs(wdir, spot["swell"]) and tp >= tp_min and hs_lo <= hs <= hs_hi
              and (ws <= glassy or offshore or is_cross(spot, ws=ws, wd=wd)) and (gu is None or gu <= gust_max(offshore)))
        ti = tinfo.get(t)
        tide_ok = ti is None or lo_t <= ti[0] <= hi_t
        if ti and spot.get("tide_rising") and not ti[1]:
            tide_ok = tide_ok and ti[0] > 0.5  # Bud Bud: liefst opkomend; afgaand alleen nog boven half tij
        val = (10 if ok else 0) + (4 if tide_ok else 0) + (2 if offshore else 0) + min(tp, 16) / 4 - ws / 8
        hours.append({"h": hr, "ok": ok, "tide_ok": tide_ok, "val": val, "hs": hs, "off": off, "tp": tp, "dir": wdir,
                      "ws": ws, "wd": wd, "tide": ti})
    good = [x for x in hours if x["ok"]]
    if not good:
        return None
    # beste aaneengesloten blok van 1-3 goede uren
    best, cur = None, []
    for x in hours + [None]:
        if x and x["ok"] and (not cur or x["h"] == cur[-1]["h"] + 1):
            cur.append(x)
            continue
        for a in range(len(cur)):
            for b in range(a, min(a + 3, len(cur))):
                blk = cur[a:b + 1]
                sc = sum(y["val"] for y in blk) / len(blk) + 0.8 * len(blk)
                if best is None or sc > best[0]:
                    best = (sc, blk)
        cur = [x] if x and x["ok"] else []
    blk = best[1]
    mid = blk[len(blk) // 2]
    return {"window": f"{blk[0]['h']:02d}–{blk[-1]['h'] + 1:02d} u", "hs": round(mid["hs"], 1), "hs_off": round(mid["off"], 1),
            "surf": surf_range(mid["hs"]), "tp": round(mid["tp"]),
            "dir": compass(mid["dir"]), "ws": round(mid["ws"]), "wd": compass(mid["wd"]),
            "tide_ok": all(y["tide_ok"] for y in blk),
            "tide": tide_label(*mid["tide"]) if mid["tide"] else None,
            "board": board_for(mid["hs"], mid["tp"], home)}


def _vals(j, var, day, light):
    h = (j or {}).get("hourly") or {}
    out = []
    for t, v in zip(h.get("time") or [], h.get(var) or []):
        if v is None or not t.startswith(day):
            continue
        hr = int(t[11:13])
        if light and not (light[0] - 0.5 <= hr <= light[1]):
            continue
        out.append(v)
    return out


def day_mean(j, var, day, light):
    v = _vals(j, var, day, light)
    return round(sum(v) / len(v), 1) if v else None


def day_max(j, var, day, light):
    v = _vals(j, var, day, light)
    return round(max(v)) if v else None


def spot_cards(alerts, per_region, today, latest):
    """Per spot de 16 dagen voor de app (startscherm per surfspot, gegroepeerd)."""
    out = []
    for reg in CFG["regions"]:
        days = per_region.get(reg["id"], {})
        data = latest["regions"].get(reg["id"], {})
        run = next(iter(sorted([r for r in alerts["all_runs"] if r["region"] == reg["id"] and r["qualifies"]],
                               key=lambda r: r["lead_days"])), None)
        for s in reg["spots"]:
            tinfo, tdays = tide_series((data.get("tide") or {}).get(s["name"]))
            sdays = []
            for k in range(16):
                ds = (today + dt.timedelta(days=k)).isoformat()
                models = days.get(ds, {})
                per = {lab: v["detail"][s["name"]] for lab, v in models.items() if s["name"] in v["detail"]}
                strict = {lab: (v.get("strict_spots") or {}).get(s["name"], False) for lab, v in models.items()}
                scd = {lab: 4 if (e["good"] and (e["powerful"] or strict.get(lab))) else e["score"] for lab, e in per.items()}
                sc = list(scd.values())
                v, pgood, counts = combine(scd, {lab: e["good"] for lab, e in per.items()}, k, reg, strict)
                plan = None
                for mm, wm, lab in PAIRS:  # ECMWF eerst, anders GFS
                    plan = best_time(s, reg, marine_for(data, s, mm),
                                     ((data.get("wind") or {}).get(s["name"]) or {}).get(wm), tinfo, ds)
                    if plan:
                        plan["model"] = lab
                        break
                hs = [e["hs"] for e in per.values()]
                light = None
                wjs = (data.get("wind") or {}).get(s["name"]) or {}
                for _, wm, _l in PAIRS:
                    light = light or daylight(wjs.get(wm)).get(ds)
                sst = day_mean((data.get("sst") or {}).get(s["name"]), "sea_surface_temperature", ds, light)
                air = None
                for _, wm, _l in PAIRS:
                    air = air if air is not None else day_max(wjs.get(wm), "temperature_2m", ds, light)
                sdays.append({"sst": sst, "air": air, "wetsuit": wetsuit_for(sst, air),
                              "sun": [f"{int(light[0]):02d}:{int(round(light[0] % 1 * 60)):02d}",
                                      f"{int(light[1]):02d}:{int(round(light[1] % 1 * 60)):02d}"] if light else None,"date": ds, "lead": k, "v": v, "p": pgood if per else None,
                              "n_models": len(per), "n_good": sum(1 for e in per.values() if e["good"]), "disagree": bool(sc) and max(sc) - min(sc) >= 2,
                              "unsure": bool(sc) and (max(sc) - min(sc) >= 2 or (v is not None and v >= 3 and not counts)),
                              "hs": round(sum(hs) / len(hs), 1) if hs else None,
                              "surf": surf_range(sum(hs) / len(hs)) if hs else None, "counts": counts,
                              "models": {lab: {**e, "strict": strict.get(lab, False)} for lab, e in per.items()},
                              "plan": plan, "tides": tdays.get(ds, []),
                              "hourly": hourly_for(s, reg, data, ds, tinfo)})
                hh = sdays[-1]["hourly"]
                sdays[-1]["parts"], sdays[-1]["tlev"] = parts_and_tide(hh, data, s, ds)
                if k >= D.get("hourly_days", 7):
                    sdays[-1]["hourly"] = None
            out.append({"name": s["name"], "group": s.get("group", reg["country"]), "region": reg["id"],
                        "lat": s["lat"], "lon": s["lon"], "surfline_id": s.get("surfline_id"), "guide": s.get("guide"),
                        "buoy": BUOY if BUOY and BUOY.get("spot") == s["name"] else None,
                        "region_name": reg["name"], "country": reg["country"], "src": s["src"],
                        "hs_range": hs_range(s, reg), "tide_pref": TIDE_NL.get(s.get("tide", "all")),
                        "run": run, "days": sdays})
    return out


def app_data(alerts, per_region, today, latest=None):
    regions = []
    for reg in CFG["regions"]:
        days = per_region.get(reg["id"], {})
        out_days = []
        for k in range(16):
            ds = (today + dt.timedelta(days=k)).isoformat()
            models = days.get(ds, {})
            counts, why = day_counts(models, k, reg)
            best = None
            for lab in LABELS:
                b = (models.get(lab) or {}).get("best")
                if b and (best is None or (b["good"] and not best["good"])):
                    best = {**b, "model": lab}
            out_days.append({
                "date": ds, "label": nl_date(ds), "lead": k, "counts": counts, "why": why,
                "score": combined_score(models, k, reg), "hs": combined_hs(models),
                "models": {lab: {"good": v["good"], "strict": v["strict"], "powerful": v["powerful"], "score": v.get("score", 0),
                                 "spots": v["spots"], "detail": v["detail"]} for lab, v in models.items()},
                "best": best,
                "board": board_for(best["hs"], best["tp"], reg["alert"].get("mode") == "home") if best and best["good"] else None})
        regions.append({"id": reg["id"], "name": reg["name"], "country": reg["country"], "alert": reg["alert"],
                        "spots": [{"name": s["name"], "src": s["src"]} for s in reg["spots"]],
                        "days": out_days, "runs": [r for r in alerts["all_runs"] if r["region"] == reg["id"]]})
    return {"generated": alerts["generated"], "fetched_at": alerts["fetched_at"],
            "new": alerts["new"], "upgraded": alerts["upgraded"], "cancelled": alerts["cancelled"],
            "problems": alerts["problems"], "regions": regions, "groups": CFG.get("groups"), "repo": CFG.get("repo"),
            "settings": settings_export(CFG),
            "spots": spot_cards(alerts, per_region, today, latest) if latest else [],
            "tiers": D.get("tiers"), "long_range_from_day": D.get("long_range_from_day")}


def render(alerts, per_region, today):
    """Basisverslag; het Claude-verslag en de web-app zijn de vormgegeven versies."""
    e = html.escape
    head = "".join(f"<th>{DAYS_NL[(today + dt.timedelta(days=k)).weekday()]}<br>{(today + dt.timedelta(days=k)).day}</th>"
                   for k in range(16))
    rows = []
    for reg in CFG["regions"]:
        days = per_region.get(reg["id"], {})
        cells = []
        for k in range(16):
            ds = (today + dt.timedelta(days=k)).isoformat()
            v = days.get(ds, {})
            counts, _ = day_counts(v, k)
            g = [m for m, x in v.items() if x["good"]]
            cls = "both" if len(g) == 2 else ("one" if g else ("none" if v else "na"))
            star = "★" if any(x["strict"] for x in v.values()) else ""
            cells.append(f'<td class="{cls}{"" if counts or not g else " weak"}">{star}</td>')
        rows.append(f"<tr><th>{e(reg['name'])}</th>{''.join(cells)}</tr>")

    def li(r, extra=""):
        cond = "" if r["qualifies"] else f" <span class='mut'>(onder drempel: {e('; '.join(r['below_threshold']))})</span>"
        return (f"<li><b>{e(r['region_name'])}</b>: {nl_date(r['start'])} t/m {nl_date(r['end'])} ({r['days']} d, over "
                f"{r['lead_days']} d) — <b>{r['tier']}</b>{extra}{cond}<br><span class='mut'>modellen eens "
                f"{r['models_agree_days']}/{r['days']} · streng {r['strict_days']} · krachtig {r['powerful_days']} · "
                f"{e(', '.join(r['spots']))}</span></li>")

    parts = []
    for key, title in (("new", "Nieuw"), ("upgraded", "Zekerder geworden")):
        if alerts[key]:
            parts.append(f"<h2>{title}</h2><ul>" + "".join(
                li(r, f" (was {r['previous_tier']})" if key == "upgraded" else "") for r in alerts[key]) + "</ul>")
    if alerts["cancelled"]:
        parts.append("<h2>Vervallen</h2><ul>" + "".join(
            f"<li>{e(c['region_name'])} {nl_date(c['start'])} t/m {nl_date(c['end'])}</li>" for c in alerts["cancelled"]) + "</ul>")
    parts.append("<h2>Alle reeksen</h2>" + ("<ul>" + "".join(li(r) for r in alerts["all_runs"]) + "</ul>"
                                            if alerts["all_runs"] else "<p>Geen reeksen in beeld.</p>"))
    if alerts["problems"]:
        parts.append("<h2>Dataproblemen</h2><ul>" + "".join(f"<li>{e(p)}</li>" for p in alerts["problems"]) + "</ul>")
    return f"""<!doctype html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Endless Waves Alerts</title>
<style>:root{{--bg:#fff;--fg:#1d1d1f;--mut:#6b6b6b;--both:#2e9d5b;--one:#9fd3ae;--none:#eee;--na:#fafafa;--line:#ddd}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151515;--fg:#eee;--mut:#9a9a9a;--both:#3fbf73;--one:#2f6b45;--none:#2a2a2a;--na:#1c1c1c;--line:#333}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif;margin:0 auto;max-width:980px;padding:16px}}
table{{border-collapse:collapse;width:100%;font-size:12px}}th,td{{border:1px solid var(--line);padding:4px;text-align:center}}
th:first-child{{text-align:left;white-space:nowrap}}td.both{{background:var(--both);color:#fff}}td.one{{background:var(--one)}}
td.weak{{opacity:.45}}td.none{{background:var(--none)}}td.na{{background:var(--na)}}.wrap{{overflow-x:auto}}.mut{{color:var(--mut)}}</style></head><body>
<h1>Endless Waves Alerts</h1><p class="mut">Voorspelling {e(str(alerts['fetched_at']))} · ECMWF en GFS via Open-Meteo</p>
{''.join(parts)}<h2>Komende 16 dagen</h2><div class="wrap"><table><tr><th>Regio</th>{head}</tr>{''.join(rows)}</table></div>
<p class="mut"><small>Donkergroen = beide modellen goed · lichtgroen = één model · vaag = telt niet mee (vanaf dag
{D.get('long_range_from_day', 8)} moeten beide modellen het eens zijn) · ★ = ook goed volgens de strenge variant.</small></p></body></html>"""


if __name__ == "__main__":
    main()
