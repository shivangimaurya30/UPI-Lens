# UPI Lens

**Payment reliability in India** · 2025 case study by Shwetansh Kumar

Which banks should a payments team investigate first? UPI Lens compares technical declines across India’s Unified Payments Interface using **Python, pandas, SQL and Excel**.

Three banks handled **31.8% of reported attempts** and accounted for **49.4% of estimated technical declines**. The analysis covers 600 monthly observations representing 239.17 billion attempts reported by NPCI’s monthly top 50 sending members.

[One-page brief](outputs/UPI-Brief.pdf) · [Interactive dashboard](index.html) · [Excel workbook](outputs/UPI-Analysis.xlsx) · [SQL queries](sql/questions.sql)

Download the repository and open **index.html** in a browser to explore the dashboard offline.

![Monthly technical decline rates. May was lowest at 0.232% and August highest at 0.543%.](docs/trend.svg)

## Operational priorities

| Sending member | Share of attempts | Estimated technical declines | Share of technical declines | Technical decline rate |
| --- | ---: | ---: | ---: | ---: |
| State Bank of India | 25.71% | 341.90M | 35.84% | 0.556% |
| Bank of India | 3.00% | 78.18M | 8.20% | 1.088% |
| India Post Payments Bank | 3.11% | 51.34M | 5.38% | 0.690% |
| **Combined** | **31.83%** | **471.42M** | **49.42%** | **0.619%** |

**Start with State Bank of India for scale.** It accounts for over a third of estimated technical declines in this sample. Check high-volume periods by response code, payment channel and retry sequence.

**Investigate the August spike at Bank of India.** Its reported technical decline rate rose from 2.44% in July to 4.32% in August before falling to 0.19% in September. Its August volume was slightly lower than July’s. Review incident timelines and switch logs alongside the data to test possible explanations.

**Keep business declines separate.** The weighted business decline rate was 7.76%, compared with 0.399% for technical declines. A business decline can result from an invalid PIN or a transaction limit. A technical decline can involve multiple systems. The monthly data cannot establish fault.

## What changed in August?

Estimated technical declines increased from 87.34M in July to 112.82M in August. The SQL compares the 49 members present in both months and accounts for entries and exits separately.

| Component | Change in estimated declines |
| --- | ---: |
| Changes in rates at August volumes | +24.06M |
| Changes in volumes at July rates | +1.47M |
| Members entering or leaving the table | −0.05M |
| **Total change** | **+25.48M** |

The decomposition is an accounting identity. It cannot show which system failed. Its components reconcile for each of the 11 monthly transitions. [See all changes](outputs/bridge.csv).

## How stable is the main result?

Removing the peak month leaves the top-three share at **49.5%**. Restricting the analysis to the 44 members present all year gives **52.4%**. Each comparison ranks members again within that sample. [Sensitivity results](outputs/sensitivity.csv)

The published rates are rounded. Allowing each technical rate to vary by half a basis point while holding reported volume and the three names fixed gives a range of **48.80% to 50.02%**. This is a rounding sensitivity check. It does not measure statistical confidence.

## Explore the project

- On the [dashboard](index.html), change the quarter, switch between the full sample and the 44 members present throughout the year, or select a bank to view its monthly results. The CSV export follows the active filters.
- In [UPI-Analysis.xlsx](outputs/UPI-Analysis.xlsx), start on **Review**. **Members** ranks all 58 observed labels. **Data** contains the 600 rows behind the formulas.
- Run [six SQL questions](sql/questions.sql) against [upi.sqlite](outputs/upi.sqlite). They cover weighting, rankings, monthly changes, sample selection and rounding.
- Read [the data notes](docs/method.md) for definitions, field names, validation and limitations.

## Reproduce the analysis

Tested with Python 3.12. The included source extract makes the analysis reproducible without accessing an API. Install the Python dependencies once in a virtual environment.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/analyze.py
python src/questions.py
python src/brief.py
python src/trend.py
python -m unittest discover -s tests -v
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. On Ubuntu, use `python3 -m venv .venv` if `python` is unavailable before activation. For just the database, CSVs and dashboard, only pandas is required. ReportLab produces the PDF.

The Excel workbook is a separate, formula-driven copy for the 2025 snapshot. The Python pipeline leaves it unchanged. [Workbook refresh instructions](docs/method.md#excel-refresh) describe how to update its data. To run the optional dashboard unit tests, use `node tests/dashboard.mjs` with Node.js 18 or newer.

## Sources and attribution

The National Payments Corporation of India publishes [UPI Ecosystem Statistics](https://www.npci.org.in/product/ecosystem-statistics/upi). This study uses its January–December 2025 top 50 remitter tables. The public [archive of raw NPCI responses](https://github.com/Anubhavkumarkanth/upi-pulse/tree/f6b25962687b00fa92f29d44ce3fea0b96afa84a/data/raw/npci) maintained by [Anubhavkumarkanth](https://github.com/Anubhavkumarkanth) supplied the source files. [The manifest](data/sources.csv) lists all 12 original endpoints, archived inputs and SHA-256 hashes.

This repository contains a selected extract of NPCI figures. The data belongs to its original publisher. The analysis and reporting code are independent of the source archive’s analysis. The PDF uses [Lato under the SIL Open Font License](docs/fonts/OFL.txt).
