DROP TABLE IF EXISTS monthly_accrual;

CREATE TABLE monthly_accrual AS
WITH eligible AS (
  SELECT
    c.month AS service_month,
    r.manufacturer,
    c.claim_id,
    c.qty,
    c.ingredient_cost,
    r.rebate_type,
    r.rebate_rate,
    r.tier1_min_qty,
    r.tier1_rate,
    r.tier2_min_qty,
    r.tier2_rate,
    COALESCE(r.admin_fee_pct, 0) AS admin_fee_pct,
    CASE
      WHEN r.ndc IS NULL THEN 0
      ELSE 1
    END AS is_rebate_eligible,
    CASE
      WHEN r.ndc IS NULL THEN 0
      WHEN r.rebate_type = 'PER_UNIT' THEN
        CASE
          WHEN r.tier2_min_qty IS NOT NULL AND c.qty >= r.tier2_min_qty THEN r.tier2_rate * c.qty
          WHEN r.tier1_min_qty IS NOT NULL AND c.qty >= r.tier1_min_qty THEN r.tier1_rate * c.qty
          ELSE r.rebate_rate * c.qty
        END
      WHEN r.rebate_type = 'PERCENT_OF_INGREDIENT' THEN
        r.rebate_rate * c.ingredient_cost
      ELSE 0
    END AS gross_rebate
  FROM claims_mock c
  LEFT JOIN rebate_contracts_mock r
    ON c.ndc = r.ndc
  WHERE c.status = 'Paid'
)
SELECT
  service_month,
  manufacturer,
  SUM(CASE WHEN is_rebate_eligible = 1 THEN 1 ELSE 0 END) AS eligible_claim_count,
  SUM(CASE WHEN is_rebate_eligible = 1 THEN qty ELSE 0 END) AS eligible_qty,
  ROUND(SUM(CASE WHEN is_rebate_eligible = 1 THEN gross_rebate ELSE 0 END)::numeric, 2) AS gross_rebate_accrual,
  ROUND(SUM(CASE WHEN is_rebate_eligible = 1 THEN gross_rebate * admin_fee_pct ELSE 0 END)::numeric, 2) AS admin_fee,
  ROUND(SUM(CASE WHEN is_rebate_eligible = 1 THEN gross_rebate * (1 - admin_fee_pct) ELSE 0 END)::numeric, 2) AS net_rebate_accrual
FROM eligible
WHERE manufacturer IS NOT NULL
GROUP BY service_month, manufacturer
ORDER BY service_month, manufacturer;