# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Site ambient pressure from archived METAR QNH (phase1-reduction-protocol.md s1, option 2).

QNH is reported rounded down to the whole hPa (WMO-No. 306 Vol I.1, 1995, FM 15 reg. 15.12.1),
so the true QNH lies in [Q, Q+1) hPa: mid-value Q+0.5, standard uncertainty 1/sqrt(12) hPa.
Site pressure follows from the ICAO standard-atmosphere relation that defines QNH:
p_site = QNH * (1 - L h / T0) ** (g0 M / (R L)), with h the site elevation.
Spatial difference between the reporting aerodrome and the site has no stated value; the spread
across stations is returned as a sensitivity, not combined into the uncertainty.
"""

import csv
import io
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bsep_sim.textio import read_user_text

T0 = 288.15          # K, ICAO standard atmosphere sea-level temperature
LAPSE = 0.0065       # K/m
EXPONENT = 5.25588   # g0 M / (R L) in the ICAO standard atmosphere

_Q = re.compile(r"\bQ(\d{4})\b")


@dataclass
class Ambient:
    p_pa: float
    u_rounding_pa: float
    station_spread_pa: float
    stations: dict
    elevation_m: float
    note: str


def qnh_to_site(qnh_hpa: float, elevation_m: float) -> float:
    return qnh_hpa * (1.0 - LAPSE * elevation_m / T0) ** EXPONENT


def read_metars(path: Path) -> list[tuple[str, datetime, int]]:
    out = []
    for row in csv.DictReader(io.StringIO(read_user_text(path))):
        m = _Q.search(row.get("metar", ""))
        if not m:
            continue
        t = datetime.strptime(row["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        out.append((row["station"], t, int(m.group(1))))
    return out


def site_ambient(metar_files: list[Path], when: datetime, elevation_m: float,
                 max_age: timedelta = timedelta(minutes=40)) -> Ambient:
    """Use, per station, the latest report at or before `when` no older than max_age."""
    if when.tzinfo is None:
        raise ValueError("when must be timezone-aware (UTC)")
    latest = {}
    for f in metar_files:
        for st, t, q in read_metars(Path(f)):
            if t <= when and when - t <= max_age and (st not in latest or t > latest[st][0]):
                latest[st] = (t, q)
    if not latest:
        raise ValueError(f"no METAR within {max_age} before {when.isoformat()}")
    ps = {st: qnh_to_site(q + 0.5, elevation_m) * 100.0 for st, (t, q) in latest.items()}
    vals = sorted(ps.values())
    mid = vals[len(vals) // 2] if len(vals) % 2 else 0.5 * (vals[len(vals) // 2 - 1] + vals[len(vals) // 2])
    u_round = qnh_to_site(1.0, elevation_m) * 100.0 / math.sqrt(12.0)
    return Ambient(
        p_pa=mid,
        u_rounding_pa=u_round,
        station_spread_pa=vals[-1] - vals[0],
        stations={st: {"report_utc": t.isoformat(), "qnh_hpa": q, "p_site_pa": round(ps[st], 1)}
                  for st, (t, q) in latest.items()},
        elevation_m=elevation_m,
        note="median over stations. u covers QNH rounding only. Station-to-site difference and "
             "elevation uncertainty not stated (UNKNOWN), station spread reported as sensitivity",
    )
