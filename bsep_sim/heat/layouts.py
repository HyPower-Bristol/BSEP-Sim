# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pieces of the split against not split comparison of cooling channels. No physics: every number comes from the cooling march."""

import math


def match_scale(dp_of_k, target, lo=0.25, hi=4.0, tol=0.01, max_calls=12) -> dict:
    """k in [lo, hi] with dp_of_k(k) = target (Pa). dp_of_k must not increase with k; ValueError or RuntimeError from it means k is too small."""
    if target <= 0:
        raise ValueError("target must be positive")
    if lo <= 0 or hi <= lo:
        raise ValueError("lo and hi must satisfy 0 < lo < hi")
    if max_calls < 1:
        raise ValueError("max_calls must be at least 1")
    if tol <= 0:
        raise ValueError("tol must be positive")

    x_lo = math.log(lo)
    x_hi = math.log(hi)

    evaluations = []  # tuples of (x, k, dp, is_finite)
    best_k = None
    best_dp = None
    best_err = float("inf")
    calls = 0

    x_lower = None  # highest x evaluated with dp >= target
    x_upper = None  # lowest x evaluated with dp < target

    def evaluate(k_candidate):
        nonlocal calls, best_k, best_dp, best_err, x_lower, x_upper
        k_val = max(lo, min(hi, float(k_candidate)))
        x_val = math.log(k_val)
        calls += 1

        try:
            dp_val = dp_of_k(k_val)
            if dp_val is None or not math.isfinite(dp_val) or dp_val <= 0:
                dp_val = float("inf")
            else:
                dp_val = float(dp_val)
        except (ValueError, RuntimeError):
            dp_val = float("inf")

        is_finite = math.isfinite(dp_val)
        evaluations.append((x_val, k_val, dp_val, is_finite))

        if is_finite:
            err = abs(dp_val - target)
            if err < best_err:
                best_err = err
                best_k = k_val
                best_dp = dp_val

        if dp_val >= target:
            x_lower = x_val if x_lower is None else max(x_lower, x_val)
        else:
            x_upper = x_val if x_upper is None else min(x_upper, x_val)

        return x_val, k_val, dp_val, is_finite

    # First evaluation at k = 1 (clamped to [lo, hi])
    k_first = max(lo, min(hi, 1.0))
    x_val, k_val, dp_val, is_finite = evaluate(k_first)

    if is_finite and abs(dp_val - target) <= tol * target:
        return {
            "k": k_val,
            "dp": dp_val,
            "calls": calls,
            "matched": True,
            "reason": "",
        }

    # Iterative search on x = ln(k)
    while calls < max_calls:
        min_b = x_lower if x_lower is not None else x_lo
        max_b = x_upper if x_upper is not None else x_hi

        if max_b - min_b < 1e-7:
            break

        finite_evals = [(ev[0], ev[2]) for ev in evaluations if ev[3]]
        x_pred = None

        if len(finite_evals) >= 2:
            above = [p for p in finite_evals if p[1] >= target]
            below = [p for p in finite_evals if p[1] < target]

            if above and below:
                p1 = min(above, key=lambda p: p[1] - target)
                p2 = min(below, key=lambda p: target - p[1])
            else:
                sorted_by_err = sorted(finite_evals, key=lambda p: abs(p[1] - target))
                p1, p2 = sorted_by_err[0], sorted_by_err[1]

            x1, dp1 = p1[0], p1[1]
            x2, dp2 = p2[0], p2[1]

            # Log-secant step (dp ~ k^-1.7 implies ln(dp) is linear in x)
            if dp1 > 0 and dp2 > 0 and dp1 != dp2 and x1 != x2:
                try:
                    ln_dp1 = math.log(dp1)
                    ln_dp2 = math.log(dp2)
                    ln_target = math.log(target)
                    if ln_dp1 != ln_dp2:
                        x_pred = x1 + (ln_target - ln_dp1) * (x2 - x1) / (ln_dp2 - ln_dp1)
                except (ValueError, ZeroDivisionError, OverflowError):
                    x_pred = None

            # Standard secant fallback
            if x_pred is None or not math.isfinite(x_pred):
                if dp1 != dp2 and x1 != x2:
                    try:
                        x_pred = x2 - (dp2 - target) * (x2 - x1) / (dp2 - dp1)
                    except ZeroDivisionError:
                        x_pred = None

        elif len(finite_evals) == 1:
            x1, dp1 = finite_evals[0]
            if dp1 > 0:
                try:
                    x_pred = x1 + (math.log(target) - math.log(dp1)) / (-1.7)
                except (ValueError, ZeroDivisionError, OverflowError):
                    x_pred = None

        # Bound/sanitize x_pred based on current knowledge
        if x_lower is not None and x_upper is not None:
            # Bracketed search
            if x_pred is None or not math.isfinite(x_pred) or not (x_lower < x_pred < x_upper):
                x_pred = (x_lower + x_upper) / 2.0
            else:
                margin = 0.05 * (x_upper - x_lower)
                if x_pred < x_lower + margin or x_pred > x_upper - margin:
                    x_pred = max(x_lower + 1e-6, min(x_upper - 1e-6, x_pred))
        elif x_lower is not None:
            # Only points >= target evaluated so far
            if x_pred is None or not math.isfinite(x_pred) or x_pred <= x_lower:
                x_pred = (x_lower + x_hi) / 2.0
            elif x_pred >= x_hi:
                x_pred = x_hi
        elif x_upper is not None:
            # Only points < target evaluated so far
            if x_pred is None or not math.isfinite(x_pred) or x_pred >= x_upper:
                x_pred = (x_lo + x_upper) / 2.0
            elif x_pred <= x_lo:
                x_pred = x_lo
        else:
            x_pred = (x_lo + x_hi) / 2.0

        # Avoid repeating evaluations at points too close to prior calls
        if any(abs(ev[0] - x_pred) < 1e-7 for ev in evaluations):
            if x_lower is not None and x_upper is not None:
                x_pred = (x_lower + x_upper) / 2.0
            elif x_lower is not None:
                x_pred = (x_lower + x_hi) / 2.0
            else:
                x_pred = (x_lo + x_upper) / 2.0

            if any(abs(ev[0] - x_pred) < 1e-7 for ev in evaluations):
                break

        x_val, k_val, dp_val, is_finite = evaluate(math.exp(x_pred))

        if is_finite and abs(dp_val - target) <= tol * target:
            return {
                "k": k_val,
                "dp": dp_val,
                "calls": calls,
                "matched": True,
                "reason": "",
            }

    if best_k is not None and best_err <= tol * target:
        return {
            "k": best_k,
            "dp": best_dp,
            "calls": calls,
            "matched": True,
            "reason": "",
        }

    finite_dps = [ev[2] for ev in evaluations if ev[3]]

    if best_k is None:
        reason = "Flow could not pass for any evaluated channel scale k in [lo, hi]."
    elif calls >= max_calls:
        reason = f"Reached maximum allowed function calls ({max_calls}) without converging within tolerance."
    elif finite_dps and all(dp < target for dp in finite_dps):
        reason = "Target pressure drop exceeds the maximum pressure drop achievable in [lo, hi]."
    elif finite_dps and all(dp > target for dp in finite_dps):
        reason = "Target pressure drop is below the minimum pressure drop achievable in [lo, hi]."
    else:
        reason = "Target pressure drop could not be matched within tolerance in [lo, hi]."

    return {
        "k": best_k,
        "dp": best_dp,
        "calls": calls,
        "matched": False,
        "reason": reason,
    }


def outside_points(value_at, x_lo, x_hi, r_t, span, k, n=240) -> list:
    """[x / r_t, height] points of a depth profile (m), with the depth times k outside span (in x / r_t)."""
    if k <= 0:
        raise ValueError("k must be > 0")
    if r_t <= 0:
        raise ValueError("r_t must be > 0")
    if x_hi <= x_lo:
        raise ValueError("x_hi must be > x_lo")
    if span[1] <= span[0]:
        raise ValueError("span end must be > span start")

    a, b = span
    lo_ratio = x_lo / r_t
    hi_ratio = x_hi / r_t

    # Generate n evenly spaced positions from lo_ratio to hi_ratio inclusive
    if n <= 1:
        raw_ratios = [lo_ratio, hi_ratio]
    else:
        raw_ratios = [lo_ratio + i * (hi_ratio - lo_ratio) / (n - 1) for i in range(n)]

    # Add extra positions: a - 1e-4, a, the throat, b, b + 1e-4 (if within [lo_ratio, hi_ratio])
    extras = [a - 1e-4, a, 0.0, b, b + 1e-4]     # 0: the throat
    for ex in extras:
        if lo_ratio <= ex <= hi_ratio:
            raw_ratios.append(ex)

    # Sort and remove duplicates closer than 1e-6
    raw_ratios.sort()
    filtered_ratios = []
    for r in raw_ratios:
        if not filtered_ratios or abs(r - filtered_ratios[-1]) > 1e-6:
            filtered_ratios.append(r)

    # Ensure boundaries lo_ratio and hi_ratio are strictly met if floating point missed exact endpoints
    if filtered_ratios[0] != lo_ratio:
        if abs(filtered_ratios[0] - lo_ratio) < 1e-6:
            filtered_ratios[0] = lo_ratio
        else:
            filtered_ratios.insert(0, lo_ratio)
    if filtered_ratios[-1] != hi_ratio:
        if abs(filtered_ratios[-1] - hi_ratio) < 1e-6:
            filtered_ratios[-1] = hi_ratio
        else:
            filtered_ratios.append(hi_ratio)

    result = []
    for rx in filtered_ratios:
        x = rx * r_t
        h = value_at(x)
        if a <= rx <= b:
            result.append([rx, h])
        else:
            result.append([rx, k * h])

    return result


def layout_numbers(x_m, area_m2, n_channels, rib_m, width_m) -> dict:
    """Flow area over all channels (mm2), rib and width (mm) and channel counts from per-station values in SI (area: one channel)."""
    # Verify all input sequences have the same length
    try:
        lengths = [len(x_m), len(area_m2), len(n_channels), len(rib_m), len(width_m)]
    except TypeError:
        raise ValueError("All inputs must be sequences.")
    
    if len(set(lengths)) > 1:
        raise ValueError("All input sequences must have the same length.")
    
    if lengths[0] == 0:
        raise ValueError("Input sequences cannot be empty.")

    # Filter out stations where area_m2, rib_m, or width_m are not finite
    valid_data = []
    for x, area, n_ch, rib, width in zip(x_m, area_m2, n_channels, rib_m, width_m):
        if (math.isfinite(area) and 
            math.isfinite(rib) and 
            math.isfinite(width) and
            math.isfinite(x) and
            math.isfinite(float(n_ch))):
            valid_data.append((x, area, int(n_ch), rib, width))

    if not valid_data:
        raise ValueError("No valid stations remaining after filtering out non-finite values.")

    # Calculate metrics for valid stations
    # Total flow area in m^2, then converted to mm^2 (1 m^2 = 1e6 mm^2)
    # Lengths in m converted to mm (1 m = 1e3 mm)
    
    stations_info = []
    for x, area, n_ch, rib, width in valid_data:
        total_area_mm2 = area * n_ch * 1e6
        min_rib_mm = rib * 1e3
        min_width_mm = width * 1e3
        
        stations_info.append({
            'x': x,
            'total_area_mm2': total_area_mm2,
            'n_channels': n_ch,
            'min_rib_mm': min_rib_mm,
            'min_width_mm': min_width_mm
        })

    # Find throat station (x nearest 0)
    throat_station = min(stations_info, key=lambda s: abs(s['x']))
    
    # Find min and max total area
    min_area_station = min(stations_info, key=lambda s: s['total_area_mm2'])
    max_area_station = max(stations_info, key=lambda s: s['total_area_mm2'])
    
    # Find min rib and min width across all valid stations
    min_rib_global = min(s['min_rib_mm'] for s in stations_info)
    min_width_global = min(s['min_width_mm'] for s in stations_info)
    
    # Find channels max (station with maximum number of channels, tie-breaker can be arbitrary, standard max uses first encountered)
    max_channels_station = max(stations_info, key=lambda s: s['n_channels'])

    return {
        "area_throat_mm2": float(throat_station['total_area_mm2']),
        "area_min_mm2": float(min_area_station['total_area_mm2']),
        "area_max_mm2": float(max_area_station['total_area_mm2']),
        "min_rib_mm": float(min_rib_global),
        "min_width_mm": float(min_width_global),
        "channels_throat": int(throat_station['n_channels']),
        "channels_max": int(max_channels_station['n_channels'])
    }
