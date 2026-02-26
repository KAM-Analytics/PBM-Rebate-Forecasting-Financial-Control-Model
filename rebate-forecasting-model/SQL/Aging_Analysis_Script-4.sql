DROP TABLE IF EXISTS cash_reconciliation_with_aging;

CREATE TABLE cash_reconciliation_with_aging AS
WITH base AS (
  SELECT
    service_month,
    manufacturer,
    net_rebate_accrual,
    cash_received,
    variance,
    variance_driver,
    (
      DATE_PART('year', AGE(DATE_TRUNC('month', CURRENT_DATE), TO_DATE(service_month || '-01', 'YYYY-MM-DD'))) * 12
      + DATE_PART('month', AGE(DATE_TRUNC('month', CURRENT_DATE), TO_DATE(service_month || '-01', 'YYYY-MM-DD')))
    )::int AS months_since_service
  FROM cash_reconciliation_with_drivers
)
SELECT
  service_month,
  manufacturer,
  net_rebate_accrual,
  cash_received,
  variance,
  variance_driver,
  months_since_service,
  CASE
    WHEN variance = 0 THEN 'No Open Balance'
    WHEN months_since_service <= 1 THEN '0-30 days (Current)'
    WHEN months_since_service = 2 THEN '31-60 days'
    WHEN months_since_service = 3 THEN '61-90 days'
    ELSE '90+ days'
  END AS aging_bucket
FROM base
ORDER BY service_month, manufacturer;