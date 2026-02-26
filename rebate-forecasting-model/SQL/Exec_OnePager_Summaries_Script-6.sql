DROP TABLE IF EXISTS exec_accrual_summary;

CREATE TABLE exec_accrual_summary AS
SELECT
  MIN(service_month) AS first_service_month,
  MAX(service_month) AS last_service_month,
  ROUND(SUM(net_rebate_accrual)::numeric, 2) AS total_net_rebate_accrued,
  ROUND(SUM(gross_rebate_accrual)::numeric, 2) AS total_gross_rebate_accrued,
  ROUND(SUM(admin_fee)::numeric, 2) AS total_admin_fee
FROM monthly_accrual;

DROP TABLE IF EXISTS exec_top_manufacturers;

CREATE TABLE exec_top_manufacturers AS
SELECT
  manufacturer,
  ROUND(SUM(net_rebate_accrual)::numeric, 2) AS total_net_rebate_accrued
FROM monthly_accrual
GROUP BY manufacturer
ORDER BY total_net_rebate_accrued DESC
LIMIT 5;

DROP TABLE IF EXISTS exec_cash_aging_summary;

CREATE TABLE exec_cash_aging_summary AS
SELECT
  ROUND(SUM(net_rebate_accrual)::numeric, 2) AS total_net_accrual,
  ROUND(SUM(cash_received)::numeric, 2) AS total_cash_received,
  ROUND(SUM(variance)::numeric, 2) AS total_open_balance,
  ROUND(
    (SUM(cash_received) / NULLIF(SUM(net_rebate_accrual), 0))::numeric
  , 4) AS pct_collected_to_date,
  aging_bucket,
  COUNT(*) AS rows_in_bucket,
  ROUND(SUM(variance)::numeric, 2) AS open_balance_in_bucket
FROM cash_reconciliation_with_aging
GROUP BY aging_bucket
ORDER BY aging_bucket;

DROP TABLE IF EXISTS exec_variance_driver_summary;

CREATE TABLE exec_variance_driver_summary AS
SELECT
  variance_driver,
  COUNT(*) AS row_count,
  ROUND(SUM(variance)::numeric, 2) AS total_variance,
  ROUND(AVG(variance)::numeric, 2) AS avg_variance
FROM cash_reconciliation_with_drivers
GROUP BY variance_driver
ORDER BY ABS(SUM(variance)) DESC;

DROP TABLE IF EXISTS exec_leakage_summary;

CREATE TABLE exec_leakage_summary AS
SELECT
  issue_type,
  issue_count
FROM rebate_leakage_report
ORDER BY issue_count DESC;

