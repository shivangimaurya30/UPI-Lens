# Data definitions and validation

## Scope

The National Payments Corporation of India (NPCI) reports monthly results for the 50 leading sending members of the Unified Payments Interface (UPI). This case study uses the 12 months of calendar year 2025. Each row represents one reported sending member in one month. Rows may include card products or payment providers. The monthly set can change, and members outside the table have no recorded activity in the sample for that month.

A sending member processes the payer side of a transaction. Counting the receiving side as well would create a risk of double counting. Attempts can include retries. The sum of reported attempts should not be compared directly with published counts of successful payments.

## Source trace

The [source extract](../data/remitters_2025.csv) retains the original spellings, volume text, percentages, IDs and serials from the archived responses. [The manifest](../data/sources.csv) lists the official JSON endpoints and the exact GitHub snapshot URLs. To check the extract against the pinned archive using the internet, run `python src/extract.py`. For a saved folder of the 12 JSON files use `python src/extract.py --local PATH`. By default verification leaves the dataset unchanged. The optional `--write` flag rebuilds both files.

## From raw fields to SQL

| Field in the raw extract | Clean field | Meaning |
| --- | --- | --- |
| id | record_id | Unique NPCI row reference for the snapshot |
| year, month | period | First day of the reporting month in ISO format |
| sr_no | source_rank | Original serial number, kept for audit |
| upi_remitter_banks | source_member, member | Supplied and standardised names |
| total_volume_in_mn | volume_m | Reported payment attempts in millions |
| approved_percent | approval_rate | Approved share of attempts |
| bd_percent | business_rate | Business decline share, including customer inputs and limit checks |
| td_percent | technical_rate | Technical decline share, including network or system failures |

Rates in SQL and generated CSVs are fractions. For example, 0.004 means 0.4%. All estimated counts whose names end in `_m` are in millions.

## Quality checks

- The pipeline requires 12 months with 50 rows each, unique record IDs and unique combinations of member and month. It rejects missing values, invalid rates, nonpositive volumes and malformed numbers.
- Two pairs of name variants for Bandhan Bank and India Post Payments Bank reduce 60 source names to 58 distinct labels. Case is also standardised for Bank of India. Names with different products remain separate.
- September has two serial numbers of 30 and no 39. Both records remain because they describe different members. The SQL recomputes volume rank from volume and name.
- The three rates sum to 100% within one basis point in every row. In 149 rows they differ by exactly one basis point after rounding. A basis point equals 0.01 percentage points. Each rate is used as published.
- Tri O Tech Solutions Private Limited reports 100% approval for 12 months. These rows remain in the volume denominator. A rounded zero cannot rule out a small number of declines.
- The [audit file](../outputs/audit.json) records the row counts and exceptions. The test suite recomputes full-year totals from the raw CSV using decimal arithmetic and reconciles all monthly changes.

## Derivations

**Counts.** For each member and month, multiply the reported volume by that row’s corresponding rate. For example, Bank of India reported 605.10M attempts at 4.32% technical declines in August, yielding an estimated 26.14032M technical declines. The extra digits support reconciliation. Presenting the result as 26.14M recognises the source precision.

**Weighted rates.** Divide the sum of estimated counts by total attempts. The unweighted mean of all 600 technical rates is 0.817%. The volume-weighted rate is 0.399%. Equal weighting would give a smaller provider the same influence as a bank with billions of attempts.

**Concentration.** Rank members by estimated technical decline count, descending. Use member name to break ties. Divide the first three members’ combined estimated declines by the estimated declines for the whole sample. Repeat with attempts for the comparison. Their combined rate is 0.619% and the remaining members’ rate is 0.296%.

**Monthly changes.** Let V0 and V1 be volumes in consecutive months and R0 and R1 their technical rates. The method first changes volume at the original rate, then changes the rate at the new volume. This assigns the interaction between volume and rate to the rate effect. Reversing the order would change the allocation but preserve the total.

| Effect | Calculation |
| --- | --- |
| Volume, matched members | (V1 − V0) × R0 |
| Rate, matched members | V1 × (R1 − R0) |
| Membership | Add V1 × R1 for entrants and subtract V0 × R0 for exits |

The 11 decompositions reconcile to the change in all estimated declines for each month. The dashboard permits a quarter’s first month to be compared with its predecessor. January lacks a predecessor within the 2025 extract.

**Rounding.** The SQL sensitivity query assumes rates were rounded to the nearest 0.01 percentage points. It applies opposite half-step adjustments to the top three and the rest, clips at zero and one and holds volume fixed. It provides illustrative bounds under these assumptions.

## SQL outputs

| View | Grain | Use |
| --- | --- | --- |
| detail | One member and month | Row estimates, month coverage and recomputed rank |
| monthly | One month | Weighted rates and month-to-month change |
| leaderboard | One member | Annual volume, rates, ranks and cumulative contribution |
| member_change | One member and month pair | Matched, entering or leaving member effects |
| bridge | One month pair | Aggregate change by component |
| sensitivity | One sample definition | Compare the full sample with alternative scopes |

## Excel refresh

The workbook covers this 600-row snapshot and its 58 standardised members. Open **Data** and filter member names to audit the inputs. **Members** uses conditional sums, counts and a tie-break rule for ranks. **Review** uses index and match to display the top three and shows monthly totals and an editable line chart.

For a revision with the same coverage and member list, paste values from the regenerated `detail.csv` in this order into **Data**. Use real Excel dates and numeric fractions for rates.

| Excel range | Content |
| --- | --- |
| B9:B608 | period |
| C9:C608 | member |
| D9:G608 | volume_m, approval_rate, business_rate, technical_rate |
| L9:L608 | record_id |

Keep the calculation columns H through K intact. Recalculate, confirm 600 records in **Review** and compare the annual and monthly totals with `monthly.csv`. For a different year or altered member list, update the calendar, member list, formulas and tests before drawing conclusions.
