DROP TABLE IF EXISTS cash_reconciliation_with_drivers;

CREATE TABLE cash_reconciliation_with_drivers AS
SELECT
  service_month,
  manufacturer,
  net_rebate_accrual,
  cash_received,
  open_accrual_balance AS variance,
  CASE
    WHEN cash_received = 0 THEN 'Timing - no remit received yet'
    WHEN open_accrual_balance > 0 THEN 'Underpayment - cash < accrual'
    WHEN open_accrual_balance < 0 THEN 'Overpayment - cash > accrual'
    ELSE 'Reconciled - accrual equals cash'
  END AS variance_driver
FROM cash_reconciliation;