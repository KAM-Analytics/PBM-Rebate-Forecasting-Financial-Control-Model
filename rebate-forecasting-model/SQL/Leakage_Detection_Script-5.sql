DROP TABLE IF EXISTS rebate_leakage_detail;

CREATE TABLE rebate_leakage_detail AS
WITH contract_window AS (
  SELECT
    MIN(TO_DATE(effective_start, 'YYYY-MM-DD')) AS min_start,
    MAX(TO_DATE(effective_end,   'YYYY-MM-DD')) AS max_end
  FROM rebate_contracts_mock
),
base AS (
  SELECT
    c.claim_id,
    c.month AS service_month,
    c.fill_date,
    TO_DATE(c.fill_date, 'YYYY-MM-DD') AS fill_date_dt,
    c.ndc,
    c.qty,
    c.status,
    r.ndc AS contract_ndc,
    r.manufacturer,
    r.effective_start,
    r.effective_end,
    TO_DATE(r.effective_start, 'YYYY-MM-DD') AS eff_start_dt,
    TO_DATE(r.effective_end,   'YYYY-MM-DD') AS eff_end_dt,
    r.rebate_type,
    r.tier1_min_qty,
    r.tier1_rate,
    r.tier2_min_qty,
    r.tier2_rate
  FROM claims_mock c
  LEFT JOIN rebate_contracts_mock r
    ON c.ndc = r.ndc
),
flagged AS (
  SELECT
    b.*,
    CASE
      WHEN b.ndc IS NULL OR TRIM(b.ndc) = '' THEN 'Missing or Invalid NDC'

      WHEN b.ndc IS NOT NULL
           AND b.contract_ndc IS NULL
           AND b.fill_date_dt BETWEEN (SELECT min_start FROM contract_window)
                                 AND (SELECT max_end   FROM contract_window)
        THEN 'Contract Join Failure (in contract window)'

      WHEN b.status = 'Reversed'
        THEN 'Reversed Claim Present'

      WHEN b.contract_ndc IS NOT NULL
           AND (b.fill_date_dt < b.eff_start_dt OR b.fill_date_dt > b.eff_end_dt)
        THEN 'Out of Contract Effective Range'

      WHEN b.status = 'Paid'
           AND b.contract_ndc IS NOT NULL
           AND b.rebate_type = 'PER_UNIT'
           AND (
                (b.tier2_min_qty IS NOT NULL AND b.qty >= b.tier2_min_qty AND b.tier2_rate IS NULL)
             OR (b.tier1_min_qty IS NOT NULL AND b.qty >= b.tier1_min_qty AND b.tier1_rate IS NULL)
           )
        THEN 'Tier Logic Issue (tier rate missing)'

      ELSE NULL
    END AS issue_type
  FROM base b
)
SELECT *
FROM flagged
WHERE issue_type IS NOT NULL;

DROP TABLE IF EXISTS rebate_leakage_report;

CREATE TABLE rebate_leakage_report AS
SELECT
  issue_type,
  COUNT(*) AS issue_count
FROM rebate_leakage_detail
GROUP BY issue_type
ORDER BY issue_count DESC;