# PBM Rebate Forecasting & Financial Control Model

---

## Executive Summary

This project demonstrates an end-to-end PBM rebate financial workflow, including:

- Claim-level rebate accrual modeling  
- Manufacturer contract application (per-unit and percent-of-ingredient logic)  
- Tier-based rebate logic  
- Cash remittance reconciliation  
- Variance classification and aging analysis  
- Revenue leakage detection controls  
- Automated executive reporting via Python PDF generation  

The objective of this project is to simulate real-world rebate finance operations and build a reproducible analytical framework that mirrors month-end financial close processes.

---

## Reviewer Snapshot



### What This Project Demonstrates

- SQL-based accrual modeling from raw claim data  
- Contract join logic and tier application  
- Net vs gross rebate economics  
- Accrual vs cash reconciliation controls  
- Variance classification (timing vs under/overpayment)  
- Aging analysis (month-based receivable tracking)  
- Leakage detection (contract join failures, reversed claims, eligibility issues)  
- Automated generation of a one-page executive PDF summary  

### Technologies Used

- PostgreSQL (via DBeaver)
- Python (pandas, reportlab)
- GitHub project structuring
- Reproducible mock data generation

---

## Overview

This repository simulates a PBM rebate financial environment using synthetic claim-level data.

The workflow mirrors an actual rebate accounting lifecycle:

1. Generate mock claim, contract, and remittance datasets
2. Calculate monthly rebate accrual by manufacturer
3. Reconcile accrued revenue to cash receipts
4. Classify variance drivers
5. Apply month-based aging
6. Detect potential revenue leakage
7. Generate a board-ready one-page financial summary

This design emphasizes modular financial modeling and separation of calculation layers (accrual → reconciliation → classification → controls).

---

## Scope & File Structure

### 1. `claims_mock.csv`

Claim-level dataset containing:

- NDC  
- Fill date  
- Ingredient cost  
- Channel (Retail / Mail / Specialty)  
- Status (Paid / Reversed)  
- Quantity and days supply  

Simulates realistic retail, mail, and specialty claim behavior.

---

### 2. `rebate_contracts_mock.csv`

Manufacturer-level contract terms including:

- Per-unit or percent-of-ingredient rebate types  
- Tier thresholds  
- Tier rates  
- Effective date ranges  
- Admin fee percentages  

---

### 3. `rebate_cash_remit_mock.csv`

Simulated remittance file:

- Service month vs remit month  
- 1–2 month payment lag  
- 94–103% payment factor variance  
- Manufacturer-level remittance detail  

---

### 4. SQL Modeling Layer

#### Accrual Script
- Filters paid claims  
- Applies contract logic  
- Applies tier logic  
- Calculates gross, admin, and net rebate  
- Aggregates by service_month and manufacturer  

#### Cash Reconciliation
- Reconciles net rebate accrual to cash received  
- Calculates open balance  

#### Variance Classification
Categorizes reconciliation differences:

- Timing  
- Underpayment  
- Overpayment  
- Reconciled  

#### Aging Analysis
Calculates months since service period and buckets balances into:

- 0–30  
- 31–60  
- 61–90  
- 90+  

#### Leakage Detection
Flags:

- Missing/invalid NDCs  
- Contract join failures  
- Reversed claims  
- Tier configuration issues  

---

### 5. Executive Reporting Layer

`generate_executive_onepager.py`

Automatically generates a one-page board-ready PDF summarizing:

- Total net rebate accrued  
- Cash collection rate  
- Open exposure  
- Variance breakdown  
- Aging distribution  
- Revenue control checks  

**Output file:**


---

## Disclaimer

All data used in this project is entirely synthetic and generated for educational and portfolio demonstration purposes.

No real patient, member, pharmacy, manufacturer, or proprietary rebate information is included.

The structure is designed to simulate real-world PBM rebate finance processes, but no actual operational data is represented.
