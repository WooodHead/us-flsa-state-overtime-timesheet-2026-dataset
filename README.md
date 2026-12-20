# U.S. FLSA & 50-State Overtime Timesheet Dataset (2026)

MIT-licensed JSON and CSV reference dataset covering federal Fair Labor Standards Act (FLSA) overtime rules, all 50 U.S. states plus the District of Columbia, 29 CFR § 785.48 7-minute time-clock rounding, meal and rest break rules, three realistic biweekly timesheet fixtures, and a zero-dependency Python 3 validator (`274` automated assertions).

Maintained as the open data companion to [LedgerKit Timesheet & Overtime Desk](https://ledgerkit.windseed.app/tools/timesheet-overtime-desk).

> **Disclaimer:** Educational reference dataset only — verify payroll compliance with official U.S. Department of Labor (DOL) / state labor agencies or qualified payroll counsel.

---

## Repository Layout

```text
.
├── data/
│   ├── us-state-overtime-rules-2026.json
│   ├── us-state-overtime-rules-2026.csv
│   ├── flsa-rounding-and-meal-breaks-2026.json
│   └── sample-timesheets/
│       ├── 01-federal-biweekly-averaging-trap.{json,csv}
│       ├── 02-california-daily-doubletime-7th-day.{json,csv}
│       └── 03-overnight-warehouse-split-and-rounding.{json,csv}
├── scripts/
│   └── overtime_rule_validator.py
└── LICENSE
```

---

## Datasets Included

| File | Records | Contents |
| --- | ---: | --- |
| `data/us-state-overtime-rules-2026.{json,csv}` | 51 | All 50 states + DC: weekly OT threshold, daily 1.5x / 2.0x triggers, 7th-day rules, NV wage-tier cutoff, meal-break summaries, citations, and official agency URLs |
| `data/flsa-rounding-and-meal-breaks-2026.json` | 60 + 11 + 6 | Complete 60-minute 7-minute/15-minute rounding lookup (29 CFR § 785.48), 6-minute tenth-hour decimal table, federal break rules, and Federal/CA/NY/WA/OR/CO meal-period comparison |
| `data/sample-timesheets/01-*` | 9 shifts | Federal FLSA biweekly non-averaging trap (`48h` W1 + `32h` W2 = `8.0h` OT; `$96.00` underpayment if averaged) |
| `data/sample-timesheets/02-*` | 12 shifts | California daily >8h (1.5x), >12h (2.0x), 7th consecutive workday, and non-pyramiding weekly cap (`107.5h` = `$3,682.50`) |
| `data/sample-timesheets/03-*` | 9 shifts | Overnight shifts crossing midnight (`21:54–08:55`) comparing exact minutes (`74.50h`) vs. 7-minute quarter-hour rounding (`74.75h`) with paid 15-min rest preserved |

---

## Key Daily & State Overtime Exceptions (2026)

| Jurisdiction | Weekly Threshold | Daily 1.5x Trigger | Daily 2.0x Trigger | Special Rule |
| --- | :---: | :---: | :---: | --- |
| **Federal (FLSA Default)** | `40h` | None | None | Each fixed 7-day workweek stands alone (29 CFR § 778.104); no biweekly averaging |
| **California (`CA`)** | `40h` | `> 8h/day` | `> 12h/day` | 7th consecutive workday in workweek: first `8h` at 1.5x, `> 8h` at 2.0x |
| **Alaska (`AK`)** | `40h` | `> 8h/day` | None | Non-pyramiding daily/weekly 1.5x (4+ employee state rule / FLSA coverage) |
| **Nevada (`NV`)** | `40h` | `> 8h/24h` (tiered) | None | Daily 1.5x applies if rate `< $18.00/hr` (1.5x `$12.00` min wage), absent agreed `4x10` |
| **Colorado (`CO`)** | `40h` | `> 12h/day` | None | Applies past `12h` per workday or `12` consecutive hours across midnight (COMPS Order) |
| **Kentucky (`KY`)** | `40h` | None | None | 7th consecutive workday at 1.5x when total hours in that workweek exceed `40h` |

*Note: Kansas (`46h`, K.S.A. § 44-1204) and Minnesota (`48h`, Minn. Stat. § 177.25) set higher state thresholds only for employers outside federal FLSA jurisdiction; FLSA-covered employers still apply `40h/week`.*

---

## Quickstart (Zero-Dependency Python 3)

Requires standard library Python 3.9+ only:

```bash
# Run all 274 assertions across datasets, rounding symmetry, and sample timesheets
python3 scripts/overtime_rule_validator.py --self-test

# Inspect a state's 2026 overtime and meal-break rules
python3 scripts/overtime_rule_validator.py state CA
python3 scripts/overtime_rule_validator.py state NV

# Calculate biweekly gross pay on a sample fixture
python3 scripts/overtime_rule_validator.py calculate data/sample-timesheets/02-california-daily-doubletime-7th-day.json

# Compare exact minutes vs. 7-minute rounding on overnight shifts
python3 scripts/overtime_rule_validator.py calculate data/sample-timesheets/03-overnight-warehouse-split-and-rounding.json --rounding exact
python3 scripts/overtime_rule_validator.py calculate data/sample-timesheets/03-overnight-warehouse-split-and-rounding.json --rounding quarter_hour_7min

# Check 7-minute quarter-hour and 6-minute tenth-hour conversion for any minute (0..59)
python3 scripts/overtime_rule_validator.py round-minutes 38
```

---

## Interactive Browser-Local Tool

- [LedgerKit Timesheet & Overtime Desk](https://ledgerkit.windseed.app/tools/timesheet-overtime-desk) — Browser-local hourly timecard, break deduction, and FLSA/state overtime workbench with zero server uploads.

---

## License & Disclaimer

Licensed under the [MIT License](LICENSE).

Educational reference dataset only — verify payroll compliance with official U.S. Department of Labor (DOL) / state labor agencies or qualified payroll counsel before running live payroll.

---

## Sources & Official References

1. **29 U.S.C. § 207 — Fair Labor Standards Act (FLSA) Maximum Hours & Overtime** (Cornell Legal Information Institute): https://www.law.cornell.edu/uscode/text/29/207
2. **29 CFR § 785.48 — Use of Time Clocks & 7-Minute Rounding Rule** (Cornell LII): https://www.law.cornell.edu/cfr/text/29/785.48
3. **29 CFR § 785.48 Official XML Text** (U.S. Government Publishing Office / GovInfo): https://www.govinfo.gov/content/pkg/CFR-2024-title29-vol3/xml/CFR-2024-title29-vol3-sec785-48.xml
4. **29 CFR § 785.18 — Paid Short Rest Periods (5–20 Minutes)** (Cornell LII): https://www.law.cornell.edu/cfr/text/29/785.18
5. **29 CFR § 785.19 — Bona Fide Unpaid Meal Periods (30+ Minutes)** (Cornell LII): https://www.law.cornell.edu/cfr/text/29/785.19
6. **29 CFR § 778.104 — Each Workweek Stands Alone (No Multi-Week Averaging)** (Cornell LII): https://www.law.cornell.edu/cfr/text/29/778.104
7. **IRS Publication 15 (Circular E), Employer's Tax Guide** (Internal Revenue Service): https://www.irs.gov/publications/p15
8. **California Department of Industrial Relations (DIR) — Overtime FAQ**: https://www.dir.ca.gov/dlse/faq_overtime.htm
9. **California Department of Industrial Relations (DIR) — Meal Periods FAQ**: https://www.dir.ca.gov/dlse/faq_mealperiods.htm
10. **Alaska Department of Labor & Workforce Development — Wage & Hour FAQ**: https://labor.alaska.gov/lss/whfaq.htm
11. **Nevada Revised Statutes NRS § 608.018 — Overtime Compensation & Wage Tiers** (Nevada Legislature): https://www.leg.state.nv.us/nrs/nrs-608.html#NRS608Sec018
12. **Nevada Office of the Labor Commissioner**: https://www.labor.nv.gov/
13. **Colorado Secretary of State — Code of Colorado Regulations (7 CCR 1103-1 COMPS Order)**: https://www.sos.state.co.us/CCR/Welcome.do
14. **New York State Department of Labor — Day of Rest & Meal Periods**: https://dol.ny.gov/day-rest-and-meal-periods
15. **Washington State Dept. of Labor & Industries — Rest Breaks, Meal Periods & Schedules**: https://www.lni.wa.gov/workers-rights/workplace-policies/rest-breaks-meal-periods-and-schedules
16. **Oregon Bureau of Labor & Industries (BOLI) — Meals and Breaks**: https://www.oregon.gov/boli/workers/Pages/meals-and-breaks.aspx

---

## More Open Datasets & WindSeed All-Access Pro

- **[2026 Verified 500 Paid Micro-SaaS Database](https://windseed.app/niche-database?from=gh-flsa-dataset)** — Live pricing tiers, billing models & backlink signals (25-row free preview + CSV/JSON).
- **[2026 Verified 300 Paid Chrome Extensions & iOS Apps](https://windseed.app/app-niches-database?from=gh-flsa-dataset)** — Paid extensions & US paid iOS apps with 60 under-4.2★ opportunity gaps.
- **[WindSeed All-Access Pro ($19/mo or $74.25/yr)](https://windseed.app/pricing?from=gh-flsa-dataset)** — Unlocks Pro exports across 128 local web tools plus both 2026 CSV databases ($12 one-time standalone each).
