-- =====================================================================
-- kpi_queries.sql
-- Digital Payments & Customer Behaviour Analytics - Bank of America
-- Author: Biswajyoti Chakraborty
-- Database: SQLite (data/payments.db). Notes for MySQL/MariaDB are given
-- where syntax differs.
-- Analysis period: 2025-01-01 to 2025-12-31. Snapshot date: 2025-12-31.
-- Each query starts with a line "-- @name: <id>" so the Python runner can
-- execute them one by one and save each result as a CSV.
-- =====================================================================


-- @name: Q01_row_counts
-- Control check: row counts per table
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'channels', COUNT(*) FROM channels
UNION ALL SELECT 'transactions', COUNT(*) FROM transactions
UNION ALL SELECT 'nudges', COUNT(*) FROM nudges;


-- @name: Q02_mau_by_month
-- K1 Monthly Active Users: customers with >= 1 successful transaction
-- MySQL: use DATE_FORMAT(txn_ts, '%Y-%m') instead of strftime
SELECT strftime('%Y-%m', txn_ts)      AS month,
       COUNT(DISTINCT customer_id)     AS mau
FROM transactions
WHERE status = 'Success'
GROUP BY month
ORDER BY month;


-- @name: Q03_mau_growth
-- K2 MAU growth % month over month, using the LAG window function
WITH mau AS (
    SELECT strftime('%Y-%m', txn_ts)  AS month,
           COUNT(DISTINCT customer_id) AS mau
    FROM transactions
    WHERE status = 'Success'
    GROUP BY month
)
SELECT month,
       mau,
       LAG(mau) OVER (ORDER BY month) AS prev_mau,
       ROUND(100.0 * (mau - LAG(mau) OVER (ORDER BY month))
             / LAG(mau) OVER (ORDER BY month), 1) AS mau_growth_pct
FROM mau
ORDER BY month;


-- @name: Q04_value_by_month
-- K3 Total payment value and K4 average transaction value, by month
SELECT strftime('%Y-%m', txn_ts)        AS month,
       COUNT(*)                          AS success_txns,
       ROUND(SUM(amount_usd), 2)         AS total_value_usd,
       ROUND(AVG(amount_usd), 2)         AS avg_txn_value_usd
FROM transactions
WHERE status = 'Success'
GROUP BY month
ORDER BY month;


-- @name: Q05_value_by_channel
-- K3 and K4 by channel for the full year
SELECT channel,
       COUNT(*)                           AS success_txns,
       ROUND(SUM(amount_usd), 2)          AS total_value_usd,
       ROUND(AVG(amount_usd), 2)          AS avg_txn_value_usd,
       ROUND(100.0 * SUM(amount_usd)
             / (SELECT SUM(amount_usd) FROM transactions WHERE status = 'Success'), 1)
                                          AS value_share_pct
FROM transactions
WHERE status = 'Success'
GROUP BY channel
ORDER BY total_value_usd DESC;


-- @name: Q06_channel_adoption
-- K5 Channel adoption %: share of each month's active customers who used the channel
WITH monthly AS (
    SELECT strftime('%Y-%m', txn_ts) AS month, customer_id, channel
    FROM transactions
    WHERE status = 'Success'
),
mau AS (
    SELECT month, COUNT(DISTINCT customer_id) AS mau FROM monthly GROUP BY month
)
SELECT m.month,
       m.channel,
       COUNT(DISTINCT m.customer_id)                           AS channel_users,
       a.mau,
       ROUND(100.0 * COUNT(DISTINCT m.customer_id) / a.mau, 1)  AS adoption_pct
FROM monthly m
JOIN mau a ON a.month = m.month
GROUP BY m.month, m.channel
ORDER BY m.month, m.channel;


-- @name: Q07_multichannel
-- K6 Multi-channel users %: active customers using 2+ channels in the month
WITH per_cust AS (
    SELECT strftime('%Y-%m', txn_ts) AS month,
           customer_id,
           COUNT(DISTINCT channel)    AS n_channels
    FROM transactions
    WHERE status = 'Success'
    GROUP BY month, customer_id
)
SELECT month,
       COUNT(*)                                                  AS mau,
       SUM(CASE WHEN n_channels >= 2 THEN 1 ELSE 0 END)           AS multi_channel_users,
       ROUND(100.0 * SUM(CASE WHEN n_channels >= 2 THEN 1 ELSE 0 END) / COUNT(*), 1)
                                                                  AS multi_channel_pct
FROM per_cust
GROUP BY month
ORDER BY month;


-- @name: Q08_txns_per_user_by_age
-- K7 Transactions per active user per month, by age band
WITH per_cust_month AS (
    SELECT strftime('%Y-%m', t.txn_ts) AS month,
           t.customer_id,
           c.age_band,
           COUNT(*) AS txns
    FROM transactions t
    JOIN customers c ON c.customer_id = t.customer_id
    WHERE t.status = 'Success'
    GROUP BY month, t.customer_id, c.age_band
)
SELECT age_band,
       COUNT(*)                     AS active_customer_months,
       SUM(txns)                    AS success_txns,
       ROUND(1.0 * SUM(txns) / COUNT(*), 2) AS txns_per_active_user
FROM per_cust_month
GROUP BY age_band
ORDER BY age_band;


-- @name: Q09_cohort_retention
-- K8 Cohort retention: % of each sign-up cohort active N months after sign-up
-- month_number 0 = sign-up month
WITH cohort AS (
    SELECT customer_id,
           strftime('%Y-%m', signup_date) AS cohort_month,
           CAST(strftime('%m', signup_date) AS INTEGER) AS cohort_m
    FROM customers
),
activity AS (
    SELECT DISTINCT customer_id,
           CAST(strftime('%m', txn_ts) AS INTEGER) AS active_m
    FROM transactions
    WHERE status = 'Success'
),
sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_size FROM cohort GROUP BY cohort_month
)
SELECT c.cohort_month,
       s.cohort_size,
       a.active_m - c.cohort_m                         AS month_number,
       COUNT(DISTINCT a.customer_id)                   AS active_customers,
       ROUND(100.0 * COUNT(DISTINCT a.customer_id) / s.cohort_size, 1) AS retention_pct
FROM cohort c
JOIN activity a ON a.customer_id = c.customer_id AND a.active_m >= c.cohort_m
JOIN sizes s    ON s.cohort_month = c.cohort_month
GROUP BY c.cohort_month, s.cohort_size, month_number
ORDER BY c.cohort_month, month_number;


-- @name: Q10_dormancy
-- K9 Dormancy rate: customers (signed up >= 90 days before the snapshot)
-- with no successful transaction in the last 90 days (2025-10-03 to 2025-12-31)
WITH eligible AS (
    SELECT customer_id FROM customers WHERE signup_date <= '2025-10-02'
),
recent AS (
    SELECT DISTINCT customer_id
    FROM transactions
    WHERE status = 'Success' AND txn_ts >= '2025-10-03'
)
SELECT COUNT(*)                                                    AS eligible_customers,
       SUM(CASE WHEN r.customer_id IS NULL THEN 1 ELSE 0 END)       AS dormant_customers,
       ROUND(100.0 * SUM(CASE WHEN r.customer_id IS NULL THEN 1 ELSE 0 END) / COUNT(*), 1)
                                                                    AS dormancy_rate_pct
FROM eligible e
LEFT JOIN recent r ON r.customer_id = e.customer_id;


-- @name: Q11_failure_by_channel
-- K11 Failure rate % (Failed + Declined) by channel
SELECT channel,
       COUNT(*)                                                       AS all_txns,
       SUM(CASE WHEN status <> 'Success' THEN 1 ELSE 0 END)            AS failed_or_declined,
       ROUND(100.0 * SUM(CASE WHEN status <> 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2)
                                                                       AS failure_rate_pct
FROM transactions
GROUP BY channel
ORDER BY failure_rate_pct DESC;


-- @name: Q12_failure_reasons_ranked
-- K11 detail: top failure reasons per channel, ranked with RANK()
WITH reasons AS (
    SELECT channel, status, failure_reason, COUNT(*) AS n
    FROM transactions
    WHERE status <> 'Success'
    GROUP BY channel, status, failure_reason
)
SELECT channel,
       status,
       failure_reason,
       n,
       RANK() OVER (PARTITION BY channel ORDER BY n DESC) AS rank_in_channel
FROM reasons
ORDER BY channel, rank_in_channel;


-- @name: Q13_failure_by_device
-- K11 detail: failure rate by device
SELECT device,
       COUNT(*) AS all_txns,
       ROUND(100.0 * SUM(CASE WHEN status <> 'Success' THEN 1 ELSE 0 END) / COUNT(*), 2)
           AS failure_rate_pct
FROM transactions
GROUP BY device
ORDER BY failure_rate_pct DESC;


-- @name: Q14_nudge_lift
-- K12 Nudge lift: share of nudges followed by >= 1 successful transaction
-- within 30 days, opened vs not opened
WITH outcome AS (
    SELECT n.nudge_id,
           n.opened_flag,
           CASE WHEN EXISTS (
                SELECT 1 FROM transactions t
                WHERE t.customer_id = n.customer_id
                  AND t.status = 'Success'
                  AND t.txn_ts >  n.sent_date
                  AND t.txn_ts <  date(n.sent_date, '+31 days')
           ) THEN 1 ELSE 0 END AS active_30d
    FROM nudges n
)
SELECT CASE WHEN opened_flag = 1 THEN 'Opened' ELSE 'Not opened' END AS nudge_group,
       COUNT(*)                         AS nudges,
       SUM(active_30d)                  AS followed_by_txn,
       ROUND(100.0 * AVG(active_30d), 1) AS active_30d_pct
FROM outcome
GROUP BY nudge_group
ORDER BY nudge_group DESC;


-- @name: Q15_rfm_segments
-- RFM segmentation in SQL with NTILE(5). Ties are broken by customer_id
-- so the result matches the Python version exactly.
WITH base AS (
    SELECT customer_id,
           CAST(julianday('2025-12-31') - julianday(MAX(date(txn_ts))) AS INTEGER) AS recency_days,
           COUNT(*)                     AS frequency,
           ROUND(SUM(amount_usd), 2)    AS monetary
    FROM transactions
    WHERE status = 'Success'
    GROUP BY customer_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC, customer_id) AS r,
           NTILE(5) OVER (ORDER BY frequency ASC,     customer_id) AS f,
           NTILE(5) OVER (ORDER BY monetary ASC,      customer_id) AS m
    FROM base
),
seg AS (
    SELECT *,
           CASE
             WHEN r >= 4 AND f >= 4 THEN 'Champions'
             WHEN f >= 4 AND r = 3  THEN 'Loyal'
             WHEN r >= 4 AND f <= 3 THEN 'Potential'
             WHEN r <= 2 AND f >= 3 THEN 'At Risk'
             WHEN r = 1  AND f <= 2 THEN 'Hibernating'
             ELSE 'Others'
           END AS segment
    FROM scored
)
SELECT segment,
       COUNT(*)                     AS customers,
       ROUND(AVG(recency_days), 0)  AS avg_recency_days,
       ROUND(AVG(frequency), 1)     AS avg_frequency,
       ROUND(SUM(monetary), 2)      AS total_value_usd
FROM seg
GROUP BY segment
ORDER BY total_value_usd DESC;


-- @name: Q16_control_checks
-- Data quality controls: every check should return 0 issues
SELECT 'Duplicate txn_id' AS check_name,
       COUNT(*) - COUNT(DISTINCT txn_id) AS issues
FROM transactions
UNION ALL
SELECT 'Txn before customer sign-up',
       COUNT(*)
FROM transactions t JOIN customers c ON c.customer_id = t.customer_id
WHERE date(t.txn_ts) < c.signup_date
UNION ALL
SELECT 'Failed/Declined without reason',
       COUNT(*) FROM transactions WHERE status <> 'Success' AND failure_reason IS NULL
UNION ALL
SELECT 'Success with a reason',
       COUNT(*) FROM transactions WHERE status = 'Success' AND failure_reason IS NOT NULL
UNION ALL
SELECT 'Txn with unknown customer',
       COUNT(*) FROM transactions t LEFT JOIN customers c ON c.customer_id = t.customer_id
WHERE c.customer_id IS NULL
UNION ALL
SELECT 'Amount <= 0',
       COUNT(*) FROM transactions WHERE amount_usd <= 0;
