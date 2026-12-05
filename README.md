# je-testing

Journal entry testing for a financial statement audit. Feed it a general ledger export (CSV or xlsx), get back
the entries that deserve a closer look, each with a score you can trace line by line to the rules that fired.

![Overview of the HTML report](docs/overview.png)

What you get from one run:

- **15 tests** on every entry: Benford first-digit and first-two-digit analysis, round amounts, weekend, holiday
  and after-hours postings, amounts just under an approval limit, split entries, unbalanced entries, exact and
  near duplicates, unusual user/account pairs, manual entries to revenue or cash, entries posted after period
  close, backdated entries and seldom-used accounts.
- **A transparent risk score**: the sum of the weights of the tests an entry hits. Weights live in a TOML file.
  Every flagged entry carries a reason list such as
  `below_threshold: amount 9,787.55 is within 5% below the 10,000 approval limit`.
- **Outputs**: an xlsx workpaper (summary, top-N selection, every flagged entry, Benford tables, one tab per
  test), one CSV per test, `results.json`, and a self-contained HTML report (frosted glass look, light and dark,
  no external URLs).
- **A synthetic ledger generator with planted anomalies** and an `eval` command that reports precision and
  recall per test against the planted labels.

Everything in this repo is synthetic. There is no real company, no real person and no real ledger anywhere in
the code, tests or screenshots.

## Quickstart

```bash
pip install -e ".[xlsx]"          # openpyxl is only needed for xlsx in/out

je-testing generate --out out/synthetic --seed 1
je-testing run out/synthetic/gl.csv --coa out/synthetic/coa.csv \
    --config out/synthetic/config.toml --out out/run
je-testing eval --seeds 1 2 3
```

`run` writes into `out/run/`:

| file | what |
|---|---|
| `workpaper.xlsx` | Summary, Top_N, All_flagged, Benford_1digit, Benford_2digit, one tab per test |
| `csv/<test>.csv` | entries hit by that test, with the reason |
| `csv/top_n.csv`, `csv/scores.csv` | top-N sample and every flagged entry, ranked |
| `csv/benford_1digit.csv`, `csv/benford_2digit.csv` | observed vs expected counts, proportions, z |
| `results.json` | population stats, per-test counts, Benford results, ranked flagged entries |
| `report.html` | one-file report: overview, tests, Benford charts, top-N sample, method |

Other options: `--history prior.csv` (use a prior period as the baseline for the rare-pair and seldom-used
tests), `--top 40` (sample size), `--no-xlsx`.

### Input format

One row per journal line. Headers are matched case-insensitively and a few common aliases are accepted
(`je_id`, `effective_date`, `posting_timestamp`, `posted_by`, `gl_account`, `dr`, `cr`, `memo`).

| column | required | notes |
|---|---|---|
| `entry_id` | yes | lines with the same id form one entry |
| `line` | no | line number; file order is used when missing |
| `date` | yes | effective (GL) date, `YYYY-MM-DD` |
| `posted_at` | yes | posting timestamp, `YYYY-MM-DD HH:MM[:SS]` |
| `user` | yes | who posted it |
| `account` | yes | GL account |
| `debit`, `credit` | yes | `1,234.50`, `$5` and `(12.00)` are understood |
| `description`, `source`, `vendor` | no | `source` drives the manual-entry and calendar-exclusion rules; `vendor` drives split entries |

The chart of accounts is optional: a CSV/xlsx with `account`, `name`, `type`. Types `revenue` and `cash` feed
the manual-entry test. Without a chart, accounts starting with `4` count as revenue and `10` as cash (both
configurable).

## The tests

| id | weight | what fires it | main settings |
|---|---:|---|---|
| `unbalanced` | 5 | total debits differ from total credits by more than half a cent | |
| `split_entries` | 4 | same user, vendor and posting day; two or more entries each under an approval limit that together reach it | `thresholds.approval` |
| `duplicate_exact` | 4 | same effective date, description (case and spaces ignored), accounts and amounts | |
| `below_threshold` | 3 | amount in `[limit x (1 - below_pct), limit)` for any approval limit | `thresholds.approval`, `below_pct` (5%) |
| `rare_user_account` | 3 | user posted to this account in at most `rare_pair_max` entries of the baseline, and the user has at least `min_user_entries` entries | `unusual.*` |
| `manual_revenue_cash` | 3 | `source` is a manual source and a line hits a revenue or cash account | `sensitive.*` |
| `after_close` | 3 | posting date after the close date of the entry's period (month end + `close_lag_days`, or an explicit date) | `period.close_lag_days`, `period.close_dates` |
| `backdated` | 3 | posting date more than `backdate_days` after the effective date | `period.backdate_days` (30) |
| `weekend` | 2 | posted on a Saturday or Sunday | `calendar.exclude_sources` |
| `holiday` | 2 | posted on a date in the holiday list | `calendar.holidays` |
| `after_hours` | 2 | posting time before `business_start` or at/after `business_end` | `calendar.business_*` |
| `duplicate_near` | 2 | same account, side and line amount in another entry within `near_days`, not an exact duplicate | `duplicates.near_days` (3) |
| `seldom_used_account` | 2 | account appears in at most `seldom_max_entries` entries of the baseline | `unusual.seldom_max_entries` (3) |
| `round_amount` | 1 | amount at least `min_amount` and a multiple of 1,000 or 500, or a whole amount ending in 000 or 999 | `round.*` |
| `benford_spike` | 1 | a debit line starts with a first-two-digit pair that the population over-uses (z above `spike_z`) | `benford.spike_z` (3.0) |

The calendar tests skip sources listed in `calendar.exclude_sources` (default `system`), because scheduled batch
jobs post at night and on weekends by design. The baseline for the rare-pair and seldom-used tests is the
period itself unless `--history` is given.

See [`examples/config.toml`](examples/config.toml) for every setting. Unknown keys are an error, so a typo does
not silently fall back to a default.

## Formulas

**Risk score.** `score(entry) = sum of weight(t) over the tests t the entry hits`. Ranking is score descending,
then amount descending, then entry id. The top `general.top_n` (25) are the sample selection. This is a
judgemental selection to direct testing, not a statistical sample.

**Benford population.** Debit-side line amounts of at least `benford.min_amount` (10). Using only debits counts
each economic amount once, since a balanced entry carries the same amount on both sides.

**Expected proportions.** For leading digit(s) `d`: `P(d) = log10(1 + 1/d)`, with `d` in 1..9 for the first-digit
test and 10..99 for the first-two-digit test.

**Chi-square.** `chi2 = sum over d of (O_d - E_d)^2 / E_d` with `E_d = N x P(d)`, and 8 or 89 degrees of
freedom. The p-value is the upper tail of the chi-square distribution, computed with the regularised incomplete
gamma function (series below `a + 1`, continued fraction above). The tests check it against
`scipy.stats.chi2.sf` to a relative error of 1e-9, and the statistic against `scipy.stats.chisquare`.

**MAD.** `MAD = (1/k) x sum over d of |O_d/N - P(d)|`, with `k` = 9 or 90 bins.

**Conformity bands.** These are Nigrini's MAD cut-offs as they are usually quoted from his book on Benford's
law. I wrote them down from memory and did not re-read the source while building this, so check them against
your own reference before relying on the label.

| test | close conformity | acceptable | marginally acceptable | nonconformity |
|---|---|---|---|---|
| first digit | up to 0.006 | 0.006 to 0.012 | 0.012 to 0.015 | above 0.015 |
| first two digits | up to 0.0012 | 0.0012 to 0.0018 | 0.0018 to 0.0022 | above 0.0022 |

**Per-bin z.** `z = (|p_o - p_e| - 1/(2N)) / sqrt(p_e (1 - p_e) / N)`, where the `1/(2N)` continuity correction
is used only when it is smaller than `|p_o - p_e|`. A first-two-digit bin is a spike when `z > spike_z` and the
observed share is above the expected share.

Two hand-checked cases are in `tests/test_benford.py`: two amounts both leading with 1 give
`chi2 = 4.643855` and `MAD = 0.155327`; `p_o = 0.40, p_e = 0.30103, N = 100` gives `z = 2.0486`.

![Benford view](docs/benford.png)

## Evaluation

`je-testing eval --seeds 1 2 3` generates one synthetic year per seed (about 2,500 entries and 5,000 lines),
plants 115 anomalous entries in each, runs every test and compares hits with the labels.

**Read this first.** I wrote the generator and the tests, so the planted anomalies are exactly the shapes the
rules look for. Recall of 1.00 everywhere below shows the pipeline works end to end (load, group, test, score,
export). It does not show these rules would catch a real fraud, which would be built to avoid them. The
false-positive counts are the more useful part, because they come from ordinary-looking synthetic activity that
I did not tune the rules against.

What the generator does: a fictional manufacturer, calendar year 2025, role-style user ids (`ap_clerk1`,
`gl_acct2`, `payroll_sys`, `batch`) and vendor codes (`VEND-0007`). Normal activity is AP invoices and payments,
AR invoices and receipts, semi-monthly payroll, monthly rent (a fixed 12,500.00), nightly depreciation by a
system user, bank-fed loan interest, month-end accruals with reversals, a few legitimate credit memos posted
manually to revenue, and a handful of controller reclasses. Amounts are log-uniform across several orders of
magnitude, so they roughly follow Benford. Plants per seed: 8 round, 6 weekend, 4 holiday, 6 after-hours,
8 just-below-limit, 4 split groups (2 or 3 entries each), 3 unbalanced, 4 exact-duplicate pairs, 4
near-duplicate pairs, 5 unusual user/account, 5 manual revenue/cash, 5 after-close, 5 backdated, 4
seldom-used-account and 30 invoices starting with 76 (a fabricated Benford spike). For duplicate pairs both the
copy and the original are labelled.

A backdated plant is also posted after its period closed, so `after_close` counts both kinds as true positives.
Every other test counts only its own kind. "FP" below includes planted entries of another kind that also trip
the test (an unusual-pair plant often also hits seldom-used); "of which clean" counts hits on entries with no
plant at all.

Pooled over seeds 1, 2, 3 (run on Windows, Python 3.14, and again on WSL Ubuntu, Python 3.11; identical output):

| test | TP | FP | of which clean | FN | precision | recall |
|---|---:|---:|---:|---:|---:|---:|
| unbalanced | 9 | 0 | 0 | 0 | 1.00 | 1.00 |
| split_entries | 30 | 47 | 38 | 0 | 0.39 | 1.00 |
| duplicate_exact | 24 | 2 | 0 | 0 | 0.92 | 1.00 |
| below_threshold | 24 | 120 | 118 | 0 | 0.17 | 1.00 |
| rare_user_account | 15 | 27 | 2 | 0 | 0.36 | 1.00 |
| manual_revenue_cash | 15 | 9 | 9 | 0 | 0.62 | 1.00 |
| after_close | 30 | 0 | 0 | 0 | 1.00 | 1.00 |
| backdated | 15 | 0 | 0 | 0 | 1.00 | 1.00 |
| weekend | 18 | 0 | 0 | 0 | 1.00 | 1.00 |
| holiday | 12 | 0 | 0 | 0 | 1.00 | 1.00 |
| after_hours | 18 | 0 | 0 | 0 | 1.00 | 1.00 |
| duplicate_near | 24 | 0 | 0 | 0 | 1.00 | 1.00 |
| seldom_used_account | 12 | 0 | 0 | 0 | 1.00 | 1.00 |
| round_amount | 24 | 36 | 36 | 0 | 0.40 | 1.00 |
| benford_spike | 90 | 121 | 118 | 0 | 0.43 | 1.00 |

Top-k recall of the risk score: the share of the 115 planted entries that land in the k highest-scored entries.
`A` is the number of planted entries (115).

| seed | entries | planted anomalous | flagged | top-50 | top-100 | top-A | top-2A |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2528 | 115 | 185 | 0.34 | 0.46 | 0.57 | 1.00 |
| 2 | 2499 | 115 | 274 | 0.32 | 0.44 | 0.55 | 1.00 |
| 3 | 2508 | 115 | 202 | 0.31 | 0.40 | 0.47 | 1.00 |

Benford results on the same data:

| seed | 1-digit MAD | conformity | 2-digit MAD | conformity | 2-digit spikes |
|---:|---:|---|---:|---|---|
| 1 | 0.0061 | acceptable conformity | 0.00173 | acceptable conformity | 76 |
| 2 | 0.0034 | close conformity | 0.00185 | marginally acceptable | 17, 76 |
| 3 | 0.0051 | close conformity | 0.00198 | marginally acceptable | 76 |

### What the numbers say, plainly

- **Recall 1.00 is by construction.** Same author, same rules. Treat it as a pipeline check.
- **`below_threshold` is noisy: 118 clean hits against 24 planted.** With amounts spread across several orders
  of magnitude, ordinary invoices, payments and receipts land in the 5% band under 10,000 or 50,000 by chance
  (118 of about 7,200 clean entries over three seeds). That is
  what this test does on real ledgers too; it needs to be read together with the user, the vendor and approvals.
- **`split_entries` fires on ordinary busy days** (38 clean hits): two invoices from the same vendor keyed by the
  same clerk on the same day that happen to add up past a limit.
- **`benford_spike` can flag a bin by chance.** Seed 2 shows a spike at 17 that was never planted, which put 118
  clean entries on the list. With 90 bins, a z limit of 3 still lets a false spike through now and then.
  The first-two-digit MAD moved from acceptable into marginal on two seeds after 30 planted invoices; the
  first-digit test barely noticed them.
- **`round_amount` hits the rent every month.** Recurring fixed charges are round on purpose. The 36 clean hits
  over three seeds are the 12 monthly rent entries in each seed.
- **`rare_user_account` mostly overlaps with other plants**: only 2 clean hits, but 25 hits on plants of other
  kinds (a manual revenue entry by a GL accountant is also a rare pair). That overlap is real behaviour, not a bug.
- **Top-k recall is middling: about half the planted entries are in the top 115.** Plants that hit a single
  weight-1 or weight-2 test (round amounts, Benford, weekend) score below ordinary entries that hit both
  `below_threshold` and `split_entries`. The top-2A column is 1.00 because every planted entry hits at least one
  test and the flagged list is not much longer than 2A, so it says little.
- The weights are my judgement, not fitted to anything. Change them to match your risk assessment.

## Limits

- Rules find the patterns they were written for. A careful fraud that looks like normal activity passes.
- Without `--history`, the rare-pair and seldom-used tests judge each period against itself, so a pattern that
  repeats all year (one user, one odd account, every month) looks normal.
- Split entries need a `vendor` column; without it the test does nothing.
- Benford needs many amounts across several orders of magnitude. Payroll, fixed fees and small populations
  will not conform and the conformity label should be ignored for them.
- Only one level of approval limits is supported (a list of global limits), not limits per user or per
  account.
- The holiday list is whatever you configure. The example config holds US federal holidays that fell on
  weekdays in 2025.
- Amounts are assumed to be in one currency. Timestamps are taken as local time with no time-zone handling.
- Large ledgers: everything runs in memory in pure Python. A few hundred thousand lines is fine; tens of
  millions is not what this was built for.

## Safety notes

- **Formula injection.** Every text cell written to CSV or xlsx that starts with `=`, `+`, `-`, `@`, a tab, a
  carriage return or a full-width variant of those is prefixed with `'`, so a description such as `=HYPERLINK(...)`
  cannot run when the workpaper is opened. Numbers are written as numbers and are left alone.
- **Paths.** Output file names are sanitised to be valid on both Windows and Linux (no separators, no reserved
  names like `CON` or `NUL`) and cannot escape the output folder. The tests run this logic against both
  `PureWindowsPath` and `PurePosixPath`.
- **HTML.** The report embeds its data as JSON with `<`, `>` and `&` escaped, and every value is escaped again
  when rendered. A test plants `</script><img onerror=...>` in a description and checks it stays inert.

## Development

```bash
pip install -e ".[dev,xlsx]"
ruff check .
pytest
```

The suite (112 tests) runs on Windows with Python 3.14 and on Ubuntu (WSL) with Python 3.11. CI runs the same on
`ubuntu-latest` and `windows-latest` with Python 3.11 and 3.14. scipy is a dev-only dependency, used to check the
chi-square code; the package itself has no required dependencies.

Screenshots in `docs/` were taken with headless Edge from `report.html` of `generate --seed 1`.
`?theme=dark` forces the dark theme:

![Benford view, dark](docs/benford-dark.png)

## Related projects

- [ledger-recon](https://github.com/chasebuilds/ledger-recon): bank and ledger reconciliation
- [ap-match](https://github.com/chasebuilds/ap-match): accounts payable three-way matching
- [gl-close](https://github.com/chasebuilds/gl-close): month-end close accruals, schedules, close calendar and tie-outs

## License

MIT, see [LICENSE](LICENSE).
