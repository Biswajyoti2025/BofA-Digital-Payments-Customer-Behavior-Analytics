# Bank of America — Digital Payments & Customer Behavior Analytics

An end-to-end business analyst portfolio project that studies how customers use digital payment channels at **Bank of America** (simulated data), who is slipping away, and where payments fail. The work runs from raw data to SQL, Python, Tableau dashboards, and a full documentation set.

> **Note:** All data is synthetic. No real Bank of America customer, merchant, or payment data was used. Bank of America is only the setting for this case study and has not reviewed or endorsed it. Benchmarks and targets are illustrative.

## Business problem

Digital payment usage is growing, but the Consumer Digital Payments team cannot see which customers are going dormant, which channels keep customers engaged, or where failed payments hurt the experience.

## Dashboards

| Growth & Customers | Failures & Retention |
|---|---|
| ![Dashboard 1](03_Tableau/dashboard_images/Dashboard_1_Growth_and_Customers.png) | ![Dashboard 2](03_Tableau/dashboard_images/Dashboard_2_Failures_and_Retention.png) |

Interactive version on Tableau Public: [BOFA Digital Payments Dashboard](https://public.tableau.com/views/BOFA_Digital_Payments_Dashboard/FailuresRetention) · [Profile](https://public.tableau.com/app/profile/biswajyoti.chakraborty)

## Key findings (FY 2025)

| Area | Finding |
|---|---|
| Scale | 64,109 transactions, 61,475 successful (95.9%), USD 6.17M payment value |
| Growth | Monthly active users rose from 330 (Jan) to 3,214 (Dec) |
| Channels | Bill Pay carries 35.5% of value; Card carries the most transactions |
| Failures | Failure rate 4.11% overall, but 6.45% for Mobile Wallet and 7.52% for Mobile Wallet on Android |
| Retention | 21.8% of eligible customers are dormant (931 of 4,265); 758 At Risk customers hold USD 983.6K |
| Stickiness | Multi-channel customers are far less likely to go dormant (16.5% vs 61.6%) |
| Nudges | Opened nudges show a small lift in 30-day activity (70.5% vs 66.6%), a correlation not proof of cause |

## Recommendations

1. Win back At Risk customers (target: re-activate 20% in 60 days)
2. Drive a second channel (multi-channel share from 60% to 65%)
3. Fix Mobile Wallet reliability on Android (failure rate below 5%)
4. Prevent Insufficient Funds declines with low-balance alerts (−25%)
5. Prove nudge impact with a 10% holdout A/B test

## Repository structure

```
BofA-Digital-Payments-Customer-Behavior-Analytics/
├── README.md
├── 01_Raw_Datasets/          Source data generated for the project
│   ├── customers.csv         5,000 customers
│   ├── transactions.csv      64,109 transactions
│   ├── nudges.csv            8,000 assistant nudges
│   └── channels.csv          4 payment channels
├── 02_SQL_Python/            Database, queries and analysis
│   ├── payments.db           SQLite database built from the raw CSVs
│   ├── BOFA_digital_payments_analytics.ipynb   Google Colab notebook (run log)
│   ├── sql/kpi_queries.sql   16 KPI queries
│   └── python/               Scripts 01–04: generate data, load DB, run SQL, analyse
├── 03_Tableau/               Visualisation
│   ├── BOFA_Digital_Payments_Dashboard.twbx    Tableau packaged workbook
│   ├── extracts/             4 extract CSVs used by the charts
│   └── dashboard_images/     Dashboard screenshots
└── 04_Project_Documents/     Documentation
    ├── BOFA_DPCBA_Analytics_Report.pdf         23-page analytics report
    ├── BOFA_DPCBA_KPI_Workbook.xlsx            11-sheet KPI workbook
    └── BOFA_DPCBA_Presentation.pptx            16-slide presentation
```

## Workflow

1. **Raw data** — 4 CSVs (customers, transactions, nudges, channels) generated in Python with Faker and NumPy (seed 42).
2. **SQL** — CSVs loaded into SQLite (`payments.db`); 16 KPI queries in `sql/kpi_queries.sql` cover MAU, channel value, cohort retention, dormancy, failures, RFM segmentation (NTILE) and nudge lift.
3. **Python** — reconciles 7 control totals against SQL (all match), builds RFM segments, cohort retention and the Tableau extracts.
4. **Tableau** — 2 dashboards and 8 worksheets built from the extract files in `03_Tableau/extracts/`.
5. **Documentation** — report, KPI workbook and presentation in `04_Project_Documents/`.

## KPI framework

Twelve KPIs in three tiers: executive (MAU, MAU growth, payment value, average transaction value), operational (channel adoption, multi-channel users, transactions per active user, failure rate) and analytical (cohort retention, dormancy, at-risk value, nudge lift).

## Tools

SQLite · SQL (window functions, CTEs) · Python (pandas, NumPy, Faker, matplotlib) · Google Colab · Tableau Public · Excel · PowerPoint · Word

## How to explore

- **Quick look:** open the dashboard images or the Tableau Public link above.
- **Numbers and narrative:** read `04_Project_Documents/BOFA_DPCBA_Analytics_Report.pdf`.
- **Queries:** open `02_SQL_Python/sql/kpi_queries.sql`.
- **Re-run:** the scripts in `02_SQL_Python/python/` are numbered in run order (01 generate, 02 load, 03 SQL KPIs, 04 analysis). They were run in Colab with the folder layout `data/`, `sql/`, `python/`, `outputs/`; adjust the file paths if you run them with this repository layout.

## Author

**Biswajyoti Chakraborty** — Business Analyst portfolio project, December 2026
