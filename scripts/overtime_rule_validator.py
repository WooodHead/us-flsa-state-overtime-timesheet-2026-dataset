#!/usr/bin/env python3
"""Zero-dependency Python 3 validator and overtime calculator for the
2026 U.S. FLSA & 50-State Overtime Timesheet Dataset.

Educational reference implementation only. Verify payroll calculations
against official U.S. DOL / state labor agency guidance or qualified counsel.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
SAMPLES_DIR = DATA_DIR / "sample-timesheets"


def parse_hhmm(hhmm: str) -> int:
    """Convert 'HH:MM' into minutes since midnight (0..1439)."""
    parts = hhmm.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid HH:MM timestamp: {hhmm!r}")
    hours, minutes = int(parts[0]), int(parts[1])
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise ValueError(f"Out-of-range HH:MM timestamp: {hhmm!r}")
    return hours * 60 + minutes


def round_quarter_hour_7min(total_minutes: int) -> int:
    """Apply 29 CFR § 785.48 7-minute / 15-minute symmetric rounding to a clock punch."""
    rem = total_minutes % 15
    if rem <= 7:
        return total_minutes - rem
    return total_minutes + (15 - rem)


def round_tenth_hour_6min(minutes_past_hour: int) -> float:
    """Convert minutes (0..59) into tenths of an hour (0.0..1.0) using 6-minute bands."""
    if not (0 <= minutes_past_hour <= 59):
        raise ValueError(f"Minutes past hour must be 0..59, got {minutes_past_hour}")
    if minutes_past_hour <= 2:
        return 0.0
    if minutes_past_hour >= 57:
        return 1.0
    return round(((minutes_past_hour + 3) // 6) * 0.1, 1)


def compute_shift_hours(shift: dict[str, Any], rounding_mode: str = "exact") -> float:
    """Calculate net compensable shift hours.

    Bona fide unpaid meal periods (>= 30 min under 29 CFR § 785.19) are deducted.
    Short paid rest breaks (5-20 min under 29 CFR § 785.18) are NOT deducted.
    """
    in_min = parse_hhmm(shift["clock_in"])
    out_min = parse_hhmm(shift["clock_out"])
    if rounding_mode == "quarter_hour_7min":
        in_min = round_quarter_hour_7min(in_min)
        out_min = round_quarter_hour_7min(out_min)
    elif rounding_mode != "exact":
        raise ValueError(f"Unsupported rounding_mode: {rounding_mode!r}")

    if shift.get("overnight") or out_min <= in_min:
        gross_min = (24 * 60 - in_min) + out_min
    else:
        gross_min = out_min - in_min

    unpaid_meal = int(shift.get("unpaid_meal_min", 0))
    net_min = max(0, gross_min - unpaid_meal)
    return round(net_min / 60.0, 4)


def calculate_workweek(
    daily_hours: list[float],
    hourly_rate: float,
    state_code: str = "US",
    nv_agreed_4x10: bool = False,
) -> dict[str, float]:
    """Compute regular (1.0x), overtime (1.5x), double-time (2.0x) hours & pay for 1 workweek.

    daily_hours should contain up to 7 workday hour totals in chronological order
    within a single fixed 168-hour workweek (29 CFR § 778.104).
    """
    code = state_code.upper()
    cleaned = [round(float(h), 4) for h in daily_hours if float(h) > 0]
    total_hours = round(sum(cleaned), 4)

    reg_candidates = 0.0
    daily_ot = 0.0
    daily_dt = 0.0

    if code == "CA":
        worked_all_seven = len(cleaned) >= 7
        for idx, h in enumerate(cleaned):
            if worked_all_seven and idx == 6:
                # 7th consecutive workday in the workweek: first 8h @ 1.5x, >8h @ 2.0x
                daily_ot += min(h, 8.0)
                daily_dt += max(0.0, h - 8.0)
            else:
                reg_candidates += min(h, 8.0)
                daily_ot += max(0.0, min(h, 12.0) - 8.0)
                daily_dt += max(0.0, h - 12.0)
        regular = min(reg_candidates, 40.0)
        weekly_ot = max(0.0, reg_candidates - 40.0)
        ot_1_5x = daily_ot + weekly_ot
        dt_2_0x = daily_dt
    elif code == "AK":
        for h in cleaned:
            reg_candidates += min(h, 8.0)
            daily_ot += max(0.0, h - 8.0)
        regular = min(reg_candidates, 40.0)
        weekly_ot = max(0.0, reg_candidates - 40.0)
        ot_1_5x = daily_ot + weekly_ot
        dt_2_0x = 0.0
    elif code == "NV":
        # NRS 608.018: daily >8h OT applies when regular rate < 1.5x NV min wage ($18.00/hr)
        # unless working a mutually agreed 4x10 schedule.
        if hourly_rate < 18.00 and not nv_agreed_4x10:
            for h in cleaned:
                reg_candidates += min(h, 8.0)
                daily_ot += max(0.0, h - 8.0)
            regular = min(reg_candidates, 40.0)
            weekly_ot = max(0.0, reg_candidates - 40.0)
            ot_1_5x = daily_ot + weekly_ot
        else:
            regular = min(total_hours, 40.0)
            ot_1_5x = max(0.0, total_hours - 40.0)
        dt_2_0x = 0.0
    elif code == "CO":
        # 7 CCR 1103-1 (COMPS Order): 1.5x over 12h/day (or 12 consecutive) or 40h/week
        for h in cleaned:
            reg_candidates += min(h, 12.0)
            daily_ot += max(0.0, h - 12.0)
        regular = min(reg_candidates, 40.0)
        weekly_ot = max(0.0, reg_candidates - 40.0)
        ot_1_5x = daily_ot + weekly_ot
        dt_2_0x = 0.0
    else:
        # Federal FLSA 40-hour workweek baseline (non-averaging)
        regular = min(total_hours, 40.0)
        ot_1_5x = max(0.0, total_hours - 40.0)
        dt_2_0x = 0.0

    regular = round(regular, 4)
    ot_1_5x = round(ot_1_5x, 4)
    dt_2_0x = round(dt_2_0x, 4)
    regular_pay = round(regular * hourly_rate, 2)
    ot_pay = round(ot_1_5x * hourly_rate * 1.5, 2)
    dt_pay = round(dt_2_0x * hourly_rate * 2.0, 2)
    gross_pay = round(regular_pay + ot_pay + dt_pay, 2)

    return {
        "total_hours": total_hours,
        "regular_hours": regular,
        "overtime_1_5x_hours": ot_1_5x,
        "double_time_2_0x_hours": dt_2_0x,
        "regular_pay_usd": regular_pay,
        "overtime_pay_usd": ot_pay,
        "double_time_pay_usd": dt_pay,
        "gross_pay_usd": gross_pay,
    }


def calculate_timesheet(
    shifts: list[dict[str, Any]],
    hourly_rate: float,
    state_code: str = "US",
    rounding_mode: str = "exact",
    nv_agreed_4x10: bool = False,
) -> dict[str, Any]:
    """Evaluate a multi-week timesheet strictly one fixed workweek at a time."""
    weeks: dict[int, list[float]] = defaultdict(list)
    for shift in shifts:
        wk = int(shift["week"])
        hours = compute_shift_hours(shift, rounding_mode=rounding_mode)
        weeks[wk].append(hours)

    week_results = {}
    totals = {
        "total_hours": 0.0,
        "regular_hours": 0.0,
        "overtime_1_5x_hours": 0.0,
        "double_time_2_0x_hours": 0.0,
        "regular_pay_usd": 0.0,
        "overtime_pay_usd": 0.0,
        "double_time_pay_usd": 0.0,
        "gross_pay_usd": 0.0,
    }
    for wk in sorted(weeks.keys()):
        res = calculate_workweek(
            weeks[wk], hourly_rate=hourly_rate, state_code=state_code, nv_agreed_4x10=nv_agreed_4x10
        )
        week_results[wk] = res
        for k in totals:
            totals[k] = round(totals[k] + res[k], 4 if "hours" in k else 2)

    return {"state_code": state_code.upper(), "rounding_mode": rounding_mode, "weeks": week_results, "totals": totals}


def run_self_test() -> int:
    """Execute comprehensive assertions across all datasets, rounding rules, and fixtures."""
    checks = 0

    def check(cond: bool, msg: str) -> None:
        nonlocal checks
        if not cond:
            raise AssertionError(f"FAIL: {msg}")
        checks += 1

    # 1. Validate 50-state + DC JSON & CSV parity
    states_json = json.loads((DATA_DIR / "us-state-overtime-rules-2026.json").read_text(encoding="utf-8"))
    jurisdictions = states_json["jurisdictions"]
    check(len(jurisdictions) == 51, "JSON has 51 jurisdictions (50 states + DC)")
    check(states_json["jurisdiction_count"] == 51, "JSON jurisdiction_count matches 51")

    with (DATA_DIR / "us-state-overtime-rules-2026.csv").open(encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    check(len(csv_rows) == 51, "CSV has 51 jurisdiction rows")

    by_code = {j["state_code"]: j for j in jurisdictions}
    check(len(by_code) == 51, "All 51 state codes are unique")
    for j, row in zip(jurisdictions, csv_rows):
        check(j["state_code"] == row["state_code"], f"CSV/JSON parity for {j['state_code']}")
        check(j["official_agency_url"].startswith("https://"), f"HTTPS agency URL for {j['state_code']}")

    # 2. Verify key statutory parameters in dataset
    check(by_code["CA"]["daily_ot_1_5x_threshold_hours"] == 8.0, "CA daily OT threshold = 8.0h")
    check(by_code["CA"]["daily_dt_2_0x_threshold_hours"] == 12.0, "CA daily DT threshold = 12.0h")
    check(by_code["CA"]["seventh_consecutive_day_rule"] == "first_8h_1_5x_over_8h_2_0x", "CA 7th-day rule recorded")
    check(by_code["AK"]["daily_ot_1_5x_threshold_hours"] == 8.0, "AK daily OT threshold = 8.0h")
    check(by_code["NV"]["daily_ot_1_5x_threshold_hours"] == 8.0, "NV daily OT threshold = 8.0h")
    check(by_code["NV"]["daily_ot_wage_tier_cutoff_usd"] == 18.00, "NV wage-tier cutoff = $18.00/hr")
    check(by_code["CO"]["daily_ot_1_5x_threshold_hours"] == 12.0, "CO daily OT threshold = 12.0h")
    check(by_code["KS"]["state_statutory_weekly_threshold_hours"] == 46.0, "KS statutory weekly = 46h (FLSA 40h)")
    check(by_code["MN"]["state_statutory_weekly_threshold_hours"] == 48.0, "MN statutory weekly = 48h (FLSA 40h)")
    check(by_code["KY"]["seventh_consecutive_day_rule"] == "seventh_day_1_5x_if_over_40h_week", "KY 7th-day rule recorded")
    check(by_code["TX"]["daily_ot_1_5x_threshold_hours"] is None, "TX follows federal 40h only")

    # 3. Validate 29 CFR § 785.48 7-minute rounding & 6-minute tenth-hour tables
    rb = json.loads((DATA_DIR / "flsa-rounding-and-meal-breaks-2026.json").read_text(encoding="utf-8"))
    qtable = rb["quarter_hour_7_minute_rounding_table"]
    check(len(qtable) == 60, "Quarter-hour table covers all 60 minutes (0..59)")
    check(sum(r["minute_delta"] for r in qtable) == 0, "7-minute rounding sum of deltas == 0 (strictly neutral)")
    check(max(r["minute_delta"] for r in qtable) == 7, "Max positive rounding delta is +7 min")
    check(min(r["minute_delta"] for r in qtable) == -7, "Max negative rounding delta is -7 min")
    for r in qtable:
        computed = round_quarter_hour_7min(r["exact_minute"])
        check(computed == r["rounded_minute"], f"7-min rounding matches table for minute {r['exact_minute']}")

    ttable = rb["tenth_hour_6_minute_conversion_table"]
    check(len(ttable) == 11, "Tenth-hour conversion table has 11 bands (0.0..1.0)")
    for band in ttable:
        for m in range(band["min_start"], band["min_end"] + 1):
            check(round_tenth_hour_6min(m) == band["decimal_hours"], f"6-min conversion matches for minute {m}")

    check(len(rb["jurisdiction_meal_and_rest_break_summary"]) == 6, "Meal/rest summary covers Federal + CA/NY/WA/OR/CO")
    check(rb["federal_timekeeping_rules"]["short_rest_breaks_29cfr785_18"]["must_be_paid"] is True, "Short rest breaks paid")
    check(rb["federal_timekeeping_rules"]["bona_fide_meal_periods_29cfr785_19"]["minimum_minutes_typical"] == 30, "Bona fide meal >= 30 min")

    # 4. Validate Sample Fixture 01: Federal Biweekly Non-Averaging Trap
    fx1 = json.loads((SAMPLES_DIR / "01-federal-biweekly-averaging-trap.json").read_text(encoding="utf-8"))
    res1 = calculate_timesheet(fx1["shifts"], fx1["hourly_rate_usd"], fx1["jurisdiction"], fx1["rounding_mode"])
    exp1 = fx1["expected_summary"]
    check(res1["totals"]["total_hours"] == exp1["total_hours"] == 80.0, "Fixture 01 total = 80.0h")
    check(res1["totals"]["regular_hours"] == exp1["regular_hours"] == 72.0, "Fixture 01 regular = 72.0h")
    check(res1["totals"]["overtime_1_5x_hours"] == exp1["overtime_1_5x_hours"] == 8.0, "Fixture 01 OT = 8.0h")
    check(res1["totals"]["gross_pay_usd"] == exp1["gross_pay_usd"] == 2016.00, "Fixture 01 gross = $2,016.00")
    check(round(res1["totals"]["gross_pay_usd"] - exp1["unlawful_biweekly_averaged_pay_usd"], 2) == 96.00, "Averaging underpayment = $96.00")

    # 5. Validate Sample Fixture 02: California Daily + Double-Time + 7th Day + Non-Pyramiding
    fx2 = json.loads((SAMPLES_DIR / "02-california-daily-doubletime-7th-day.json").read_text(encoding="utf-8"))
    res2 = calculate_timesheet(fx2["shifts"], fx2["hourly_rate_usd"], "CA", "exact")
    exp2 = fx2["expected_summary"]
    check(res2["weeks"][1]["regular_hours"] == 40.0, "Fixture 02 W1 regular = 40.0h")
    check(res2["weeks"][1]["overtime_1_5x_hours"] == 21.5, "Fixture 02 W1 OT = 21.5h")
    check(res2["weeks"][1]["double_time_2_0x_hours"] == 3.0, "Fixture 02 W1 DT = 3.0h (1h Tue + 2h Sun 7th day)")
    check(res2["weeks"][1]["gross_pay_usd"] == 2347.50, "Fixture 02 W1 gross = $2,347.50")
    check(res2["weeks"][2]["regular_hours"] == 40.0, "Fixture 02 W2 regular = 40.0h (non-pyramiding)")
    check(res2["weeks"][2]["overtime_1_5x_hours"] == 3.0, "Fixture 02 W2 OT = 3.0h (Mon 11h, no double count)")
    check(res2["weeks"][2]["double_time_2_0x_hours"] == 0.0, "Fixture 02 W2 DT = 0.0h")
    check(res2["totals"]["gross_pay_usd"] == exp2["gross_pay_usd"] == 3682.50, "Fixture 02 biweekly gross = $3,682.50")
    res2_flsa = calculate_timesheet(fx2["shifts"], fx2["hourly_rate_usd"], "TX", "exact")
    check(res2_flsa["totals"]["gross_pay_usd"] == exp2["federal_flsa_equivalent_gross_usd"] == 3637.50, "Fixture 02 FLSA comparison = $3,637.50")

    # 6. Validate Sample Fixture 03: Overnight Shifts + Exact vs 7-Minute Rounding
    fx3 = json.loads((SAMPLES_DIR / "03-overnight-warehouse-split-and-rounding.json").read_text(encoding="utf-8"))
    res3_exact = calculate_timesheet(fx3["shifts"], fx3["hourly_rate_usd"], "IL", "exact")
    res3_round = calculate_timesheet(fx3["shifts"], fx3["hourly_rate_usd"], "IL", "quarter_hour_7min")
    exp3 = fx3["expected_summary"]
    check(res3_exact["totals"]["total_hours"] == exp3["exact_total_hours"] == 74.5, "Fixture 03 exact total = 74.5h")
    check(res3_exact["totals"]["overtime_1_5x_hours"] == exp3["exact_overtime_1_5x_hours"] == 2.5, "Fixture 03 exact OT = 2.5h")
    check(res3_exact["totals"]["gross_pay_usd"] == exp3["exact_gross_pay_usd"] == 1666.50, "Fixture 03 exact gross = $1,666.50")
    check(res3_round["totals"]["total_hours"] == exp3["rounded_7min_total_hours"] == 74.75, "Fixture 03 7-min rounded total = 74.75h")
    check(res3_round["totals"]["gross_pay_usd"] == exp3["rounded_7min_gross_pay_usd"] == 1672.00, "Fixture 03 7-min rounded gross = $1,672.00")
    check(round(res3_round["totals"]["gross_pay_usd"] - res3_exact["totals"]["gross_pay_usd"], 2) == exp3["rounding_variance_usd"] == 5.50, "Fixture 03 rounding variance = $5.50")

    # Verify CSV fixtures match JSON shift row counts
    for stem in [
        "01-federal-biweekly-averaging-trap",
        "02-california-daily-doubletime-7th-day",
        "03-overnight-warehouse-split-and-rounding",
    ]:
        j_shifts = json.loads((SAMPLES_DIR / f"{stem}.json").read_text(encoding="utf-8"))["shifts"]
        with (SAMPLES_DIR / f"{stem}.csv").open(encoding="utf-8") as f:
            c_rows = list(csv.DictReader(f))
        check(len(j_shifts) == len(c_rows), f"CSV/JSON shift count parity for {stem}")

    # 7. State-specific edge cases (NV wage-tier, AK daily, CO 12h, CA short-week 13h shift)
    nv_low = calculate_workweek([10.0, 10.0, 10.0, 6.0], hourly_rate=16.00, state_code="NV")
    check(nv_low["regular_hours"] == 30.0 and nv_low["overtime_1_5x_hours"] == 6.0, "NV <$18/hr triggers 6h daily OT on 36h week")
    nv_high = calculate_workweek([10.0, 10.0, 10.0, 6.0], hourly_rate=18.00, state_code="NV")
    check(nv_high["regular_hours"] == 36.0 and nv_high["overtime_1_5x_hours"] == 0.0, "NV >=$18/hr has 0h daily OT on 36h week")
    nv_4x10 = calculate_workweek([10.0, 10.0, 10.0, 10.0], hourly_rate=15.00, state_code="NV", nv_agreed_4x10=True)
    check(nv_4x10["regular_hours"] == 40.0 and nv_4x10["overtime_1_5x_hours"] == 0.0, "NV agreed 4x10 schedule exempt from 8h daily OT")

    ak_week = calculate_workweek([10.0, 10.0, 10.0, 6.0], hourly_rate=25.00, state_code="AK")
    check(ak_week["regular_hours"] == 30.0 and ak_week["overtime_1_5x_hours"] == 6.0, "AK triggers daily OT >8h even under 40h/week")

    co_week = calculate_workweek([14.0, 10.0, 10.0], hourly_rate=25.00, state_code="CO")
    check(co_week["regular_hours"] == 32.0 and co_week["overtime_1_5x_hours"] == 2.0, "CO triggers 2h daily OT >12h on 34h week")

    ca_short = calculate_workweek([13.0, 6.0, 6.0, 6.0, 6.0], hourly_rate=30.00, state_code="CA")
    check(ca_short["regular_hours"] == 32.0 and ca_short["overtime_1_5x_hours"] == 4.0 and ca_short["double_time_2_0x_hours"] == 1.0, "CA 37h week with 13h day owes 4h OT + 1h DT")

    print(f"ALL {checks} SELF-TEST ASSERTIONS PASSED.")
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="2026 U.S. FLSA & 50-State Overtime Validator & CLI")
    parser.add_argument("--self-test", action="store_true", help="Run full dataset and formula self-test suite")
    sub = parser.add_subparsers(dest="command")

    p_state = sub.add_parser("state", help="Look up 2026 overtime rules for a state code (e.g. CA, NV, CO)")
    p_state.add_argument("code", help="2-letter USPS state code (e.g. CA, TX, DC)")

    p_calc = sub.add_parser("calculate", help="Calculate payroll for a sample JSON timesheet")
    p_calc.add_argument("fixture", help="Path to timesheet JSON file")
    p_calc.add_argument("--state", help="Override 2-letter state code")
    p_calc.add_argument("--rounding", choices=["exact", "quarter_hour_7min"], help="Override rounding mode")

    p_round = sub.add_parser("round-minutes", help="Test 7-minute quarter-hour and 6-minute tenth-hour rounding")
    p_round.add_argument("minute", type=int, help="Minute past the hour (0..59)")

    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return 0

    if args.command == "state":
        data = json.loads((DATA_DIR / "us-state-overtime-rules-2026.json").read_text(encoding="utf-8"))
        lookup = {j["state_code"]: j for j in data["jurisdictions"]}
        code = args.code.upper()
        if code not in lookup:
            print(f"Unknown state code: {code}", file=sys.stderr)
            return 1
        print(json.dumps(lookup[code], indent=2))
        return 0

    if args.command == "calculate":
        fx = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
        res = calculate_timesheet(
            fx["shifts"],
            hourly_rate=fx["hourly_rate_usd"],
            state_code=args.state or fx["jurisdiction"],
            rounding_mode=args.rounding or fx["rounding_mode"],
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "round-minutes":
        m = args.minute
        print(json.dumps({
            "exact_minute": m,
            "quarter_hour_7min_rounded_minute": round_quarter_hour_7min(m),
            "quarter_hour_decimal": round(round_quarter_hour_7min(m) / 60.0, 2),
            "tenth_hour_6min_decimal": round_tenth_hour_6min(m),
        }, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
