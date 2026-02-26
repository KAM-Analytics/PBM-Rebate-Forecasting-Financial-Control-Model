import os
from datetime import datetime, timedelta
import numpy as np
import pandas as pd


def generate_claims(out_path: str, n_rows: int = 3000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    start_date = datetime(2025, 7, 1)
    end_date = datetime(2026, 1, 31)
    days = (end_date - start_date).days + 1

    drug_catalog = [
        ("00011-1111-01", "Atorvastatin 20mg"),
        ("00022-2222-02", "Lisinopril 10mg"),
        ("00033-3333-03", "Metformin ER 500mg"),
        ("00044-4444-04", "Omeprazole 20mg"),
        ("00055-5555-05", "Sertraline 50mg"),
        ("00066-6666-06", "Semaglutide 1mg Pen"),
        ("00077-7777-07", "Adalimumab 40mg"),
        ("00088-8888-08", "Apixaban 5mg"),
        ("00099-9999-09", "Insulin Glargine Pen"),
        ("00100-0001-10", "Fluticasone/Salmeterol 250/50"),
        ("00111-0101-11", "Ustekinumab 90mg"),
        ("00122-0202-12", "Empagliflozin 10mg"),
    ]
    ndcs, drug_names = zip(*drug_catalog)

    base_cost = {
        "Atorvastatin 20mg": 12,
        "Lisinopril 10mg": 8,
        "Metformin ER 500mg": 15,
        "Omeprazole 20mg": 10,
        "Sertraline 50mg": 18,
        "Semaglutide 1mg Pen": 900,
        "Adalimumab 40mg": 6200,
        "Apixaban 5mg": 560,
        "Insulin Glargine Pen": 320,
        "Fluticasone/Salmeterol 250/50": 290,
        "Ustekinumab 90mg": 13500,
        "Empagliflozin 10mg": 520,
    }

    disp_fee = {"Retail": 1.75, "Mail": 2.25, "Specialty": 4.50}
    channels = ["Retail", "Mail", "Specialty"]
    channel_probs = [0.72, 0.18, 0.10]

    status_choices = ["Paid", "Reversed"]
    status_probs = [0.965, 0.035]

    days_supply_options = np.array([30, 60, 90])
    days_supply_probs = np.array([0.75, 0.10, 0.15])

    n_members = 800
    n_pharmacies = 180
    member_ids = [f"M{str(i).zfill(6)}" for i in range(1, n_members + 1)]
    pharmacy_ids = [f"P{str(i).zfill(5)}" for i in range(1, n_pharmacies + 1)]

    fill_dates = pd.Series([start_date + timedelta(days=int(rng.integers(0, days))) for _ in range(n_rows)])
    fill_dates = pd.to_datetime(fill_dates)

    df = pd.DataFrame({
        "claim_id": [f"C{str(i).zfill(8)}" for i in range(1, n_rows + 1)],
        "fill_date": fill_dates.dt.strftime("%Y-%m-%d"),
    })
    df["month"] = fill_dates.dt.strftime("%Y-%m")
    df["member_id"] = rng.choice(member_ids, size=n_rows, replace=True)
    df["pharmacy_id"] = rng.choice(pharmacy_ids, size=n_rows, replace=True)

    drug_weights = np.array([0.14, 0.12, 0.12, 0.10, 0.09, 0.06, 0.03, 0.07, 0.08, 0.07, 0.02, 0.10])
    drug_weights = drug_weights / drug_weights.sum()
    drug_idx = rng.choice(len(drug_catalog), size=n_rows, p=drug_weights)
    df["ndc"] = [ndcs[i] for i in drug_idx]
    df["drug_name"] = [drug_names[i] for i in drug_idx]

    is_specialty_drug = df["drug_name"].isin(["Adalimumab 40mg", "Ustekinumab 90mg"])
    channel_rand = rng.random(n_rows)
    df["channel"] = np.where(
        is_specialty_drug,
        np.where(channel_rand < 0.85, "Specialty", np.where(channel_rand < 0.93, "Mail", "Retail")),
        rng.choice(channels, size=n_rows, p=channel_probs)
    )

    df["days_supply"] = rng.choice(days_supply_options, size=n_rows, p=days_supply_probs).astype(int)

    def gen_qty(ds: int) -> int:
        base = ds / 30
        return max(1, int(round(base + rng.normal(0, 0.25))))

    df["qty"] = [gen_qty(int(ds)) for ds in df["days_supply"]]

    def ingredient_cost_row(drug: str, qty: int, channel: str) -> float:
        base = base_cost[drug]
        ch_mult = 0.97 if channel == "Mail" else (1.00 if channel == "Retail" else 1.02)
        if base < 50:
            noise = rng.normal(0, 2.5)
        elif base < 1000:
            noise = rng.normal(0, base * 0.06)
        else:
            noise = rng.normal(0, base * 0.04)
        cost = max(0.5, (base * ch_mult + noise) * qty)
        return round(float(cost), 2)

    df["ingredient_cost"] = [
        ingredient_cost_row(d, int(q), c) for d, q, c in zip(df["drug_name"], df["qty"], df["channel"])
    ]
    df["dispensing_fee"] = [round(float(disp_fee[c] + rng.normal(0, 0.25)), 2) for c in df["channel"]]
    df["dispensing_fee"] = df["dispensing_fee"].clip(lower=0.50)
    df["total_paid"] = (df["ingredient_cost"] + df["dispensing_fee"]).round(2)

    df["status"] = rng.choice(status_choices, size=n_rows, p=status_probs)

    # Represent reversals as negative amounts (common accounting pattern)
    rev_mask = df["status"].eq("Reversed")
    df.loc[rev_mask, "ingredient_cost"] = (-df.loc[rev_mask, "ingredient_cost"]).round(2)
    df.loc[rev_mask, "dispensing_fee"] = (-df.loc[rev_mask, "dispensing_fee"]).round(2)
    df.loc[rev_mask, "total_paid"] = (-df.loc[rev_mask, "total_paid"]).round(2)

    df = df[
        ["claim_id","fill_date","month","member_id","pharmacy_id","ndc","drug_name","qty","days_supply",
         "ingredient_cost","dispensing_fee","total_paid","channel","status"]
    ]

    df.to_csv(out_path, index=False)
    return df


def generate_contracts(out_path: str) -> pd.DataFrame:
    contracts = [
        ("00011-1111-01", "GenericCo", "PER_UNIT", 1.25, None, None, None, None, 0.03, "Standard generic rebate"),
        ("00022-2222-02", "GenericCo", "PER_UNIT", 0.90, None, None, None, None, 0.03, "Low-cost ACE inhibitor"),
        ("00033-3333-03", "GenericCo", "PER_UNIT", 1.10, 2, 1.25, 3, 1.40, 0.03, "Volume tiered generic"),
        ("00044-4444-04", "AcidPharma", "PER_UNIT", 1.50, None, None, None, None, 0.04, "Preferred PPI rebate"),
        ("00055-5555-05", "MoodThera", "PER_UNIT", 2.25, 2, 2.50, 3, 2.75, 0.04, "Tiered SSRI rebate"),
        ("00066-6666-06", "GLP1Bio", "PERCENT_OF_INGREDIENT", 0.15, None, None, None, None, 0.05, "High-cost GLP-1 rebate"),
        ("00077-7777-07", "Immunexis", "PERCENT_OF_INGREDIENT", 0.22, None, None, None, None, 0.06, "Specialty biologic contract"),
        ("00088-8888-08", "CardioLife", "PERCENT_OF_INGREDIENT", 0.18, None, None, None, None, 0.05, "Branded anticoagulant"),
        ("00099-9999-09", "InsuMed", "PERCENT_OF_INGREDIENT", 0.20, None, None, None, None, 0.05, "Insulin value-based agreement"),
        ("00100-0001-10", "RespiraCorp", "PERCENT_OF_INGREDIENT", 0.16, None, None, None, None, 0.05, "Respiratory brand contract"),
        ("00111-0101-11", "Immunexis", "PERCENT_OF_INGREDIENT", 0.25, None, None, None, None, 0.06, "Ultra high-cost specialty"),
        ("00122-0202-12", "SGLT2Health", "PERCENT_OF_INGREDIENT", 0.17, None, None, None, None, 0.05, "Diabetes performance rebate"),
    ]

    df_contracts = pd.DataFrame(contracts, columns=[
        "ndc","manufacturer","rebate_type","rebate_rate",
        "tier1_min_qty","tier1_rate","tier2_min_qty","tier2_rate",
        "admin_fee_pct","eligibility_notes"
    ])
    df_contracts["effective_start"] = "2025-07-01"
    df_contracts["effective_end"] = "2026-12-31"

    df_contracts = df_contracts[[
        "ndc","manufacturer","effective_start","effective_end",
        "rebate_type","rebate_rate",
        "tier1_min_qty","tier1_rate","tier2_min_qty","tier2_rate",
        "admin_fee_pct","eligibility_notes"
    ]]

    df_contracts.to_csv(out_path, index=False)
    return df_contracts


def generate_remits(out_path: str, seed: int = 123) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    claims = pd.read_csv("data/claims_mock.csv")
    contracts = pd.read_csv("data/rebate_contracts_mock.csv")

    df = claims.merge(contracts, on="ndc", how="left")
    df = df[df["status"] == "Paid"].copy()

    def calc_rebate(row):
        if row["rebate_type"] == "PER_UNIT":
            if pd.notna(row["tier2_min_qty"]) and row["qty"] >= row["tier2_min_qty"]:
                return row["tier2_rate"] * row["qty"]
            elif pd.notna(row["tier1_min_qty"]) and row["qty"] >= row["tier1_min_qty"]:
                return row["tier1_rate"] * row["qty"]
            else:
                return row["rebate_rate"] * row["qty"]
        elif row["rebate_type"] == "PERCENT_OF_INGREDIENT":
            return row["rebate_rate"] * row["ingredient_cost"]
        return 0

    df["gross_rebate"] = df.apply(calc_rebate, axis=1)
    df["admin_fee"] = df["gross_rebate"] * df["admin_fee_pct"]
    df["net_rebate"] = df["gross_rebate"] - df["admin_fee"]

    accrual = df.groupby(["month", "manufacturer"], as_index=False)["net_rebate"].sum()
    accrual.rename(columns={"month": "service_month", "net_rebate": "expected_net_rebate"}, inplace=True)

    cash_rows = []
    for _, row in accrual.iterrows():
        service_month = row["service_month"]
        manufacturer = row["manufacturer"]
        expected_amt = float(row["expected_net_rebate"])

        payment_factor = float(rng.uniform(0.94, 1.03))  # under/over pay simulation
        cash_amt = round(expected_amt * payment_factor, 2)

        service_date = pd.to_datetime(service_month + "-01")
        lag_months = int(rng.choice([1, 2]))
        remit_month = (service_date + pd.DateOffset(months=lag_months)).strftime("%Y-%m")

        remit_id = f"R{int(rng.integers(100000, 999999))}"
        remit_detail = f"{lag_months}-month lag; factor {round(payment_factor, 3)}"

        cash_rows.append([remit_id, remit_month, service_month, manufacturer, cash_amt, remit_detail])

    cash_df = pd.DataFrame(cash_rows, columns=[
        "remit_id","remit_month","service_month","manufacturer","cash_received","remit_detail"
    ])
    cash_df.to_csv(out_path, index=False)
    return cash_df


def main():
    os.makedirs("data", exist_ok=True)
    os.makedirs("outputs", exist_ok=True)

    print("Generating mock claims...")
    generate_claims("data/claims_mock.csv")

    print("Generating mock rebate contracts...")
    generate_contracts("data/rebate_contracts_mock.csv")

    print("Generating mock rebate cash remits...")
    generate_remits("data/rebate_cash_remit_mock.csv")

    print("Done. CSVs written to ./data/")


if __name__ == "__main__":
    main()
