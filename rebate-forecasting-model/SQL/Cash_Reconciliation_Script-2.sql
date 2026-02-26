DROP TABLE IF EXISTS cash_reconciliation;

CREATE TABLE cash_reconciliation AS
WITH cash AS (
  SELECT
    service_month,
    manufacturer,
    ROUND(SUM(cash_received)::numeric, 2) AS cash_received
  FROM rebate_cash_remit_mock
  GROUP BY service_month, manufacturer
)
SELECT
  a.service_month,
  a.manufacturer,
  a.net_rebate_accrual,
  COALESCE(c.cash_received, 0) AS cash_received,
  ROUND((a.net_rebate_accrual - COALESCE(c.cash_received, 0))::numeric, 2) AS open_accrual_balance
FROM monthly_accrual a
LEFT JOIN cash c
  ON a.service_month = c.service_month
 AND a.manufacturer = c.manufacturer
ORDER BY a.service_month, a.manufacturer;
