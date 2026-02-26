import os
import pandas as pd
from datetime import datetime

from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib import pagesizes, colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch


def money(x: float) -> str:
    try:
        return f"${x:,.2f}"
    except Exception:
        return "$0.00"


def pct(x: float) -> str:
    try:
        return f"{x*100:.1f}%"
    except Exception:
        return "0.0%"


# -----------------------------
# Load Data (relative to project root)
# -----------------------------
claims = pd.read_csv("data/claims_mock.csv")
contracts = pd.read_csv("data/rebate_contracts_mock.csv")
remits = pd.read_csv("data/rebate_cash_remit_mock.csv")

# -----------------------------
# Accrual Calculation
# -----------------------------
df = claims.merge(contracts, on="ndc", how="left")
df = df[df["status"] == "Paid"].copy()

def calc_rebate(row):
    if row["rebate_type"] == "PER_UNIT":
        if pd.notna(row["tier2_min_qty"]) and row["qty"] >= row["tier2_min_qty"]:
            return row["tier2_rate"] * row["qty"]
        if pd.notna(row["tier1_min_qty"]) and row["qty"] >= row["tier1_min_qty"]:
            return row["tier1_rate"] * row["qty"]
        return row["rebate_rate"] * row["qty"]
    if row["rebate_type"] == "PERCENT_OF_INGREDIENT":
        return row["rebate_rate"] * row["ingredient_cost"]
    return 0.0

df["gross_rebate"] = df.apply(calc_rebate, axis=1)
df["admin_fee"] = df["gross_rebate"] * df["admin_fee_pct"].fillna(0)
df["net_rebate"] = df["gross_rebate"] - df["admin_fee"]

monthly = (
    df.groupby(["month", "manufacturer"], as_index=False)
      .agg(
          eligible_claim_count=("claim_id", "count"),
          eligible_qty=("qty", "sum"),
          gross_rebate_accrual=("gross_rebate", "sum"),
          admin_fee=("admin_fee", "sum"),
          net_rebate_accrual=("net_rebate", "sum"),
      )
      .rename(columns={"month": "service_month"})
)

# -----------------------------
# Cash Reconciliation
# -----------------------------
cash = (
    remits.groupby(["service_month", "manufacturer"], as_index=False)["cash_received"]
         .sum()
)

recon = monthly.merge(cash, on=["service_month", "manufacturer"], how="left")
recon["cash_received"] = recon["cash_received"].fillna(0.0)
recon["variance"] = recon["net_rebate_accrual"] - recon["cash_received"]

def classify(row):
    if row["cash_received"] == 0:
        return "Timing"
    if row["variance"] > 0:
        return "Underpayment"
    if row["variance"] < 0:
        return "Overpayment"
    return "Reconciled"

recon["variance_driver"] = recon.apply(classify, axis=1)

# Month-based aging
today_month = datetime.today().strftime("%Y-%m")
today_dt = pd.to_datetime(today_month + "-01")
svc_dt = pd.to_datetime(recon["service_month"] + "-01")
months_since = (today_dt.year - svc_dt.dt.year) * 12 + (today_dt.month - svc_dt.dt.month)
recon["months_since_service"] = months_since.astype(int)

def aging_bucket(m: int, variance: float) -> str:
    if abs(variance) < 1e-9:
        return "No Open Balance"
    if m <= 1:
        return "0–30"
    if m == 2:
        return "31–60"
    if m == 3:
        return "61–90"
    return "90+"

recon["aging_bucket"] = [
    aging_bucket(int(m), float(v)) for m, v in zip(recon["months_since_service"], recon["variance"])
]

# -----------------------------
# Controls / Leakage counts
# -----------------------------
reversed_claims = int((claims["status"] == "Reversed").sum())
missing_ndc = int(claims["ndc"].isna().sum() + (claims["ndc"].astype(str).str.strip() == "").sum())

paid = claims[claims["status"] == "Paid"].copy()
paid_join = paid.merge(contracts[["ndc"]].drop_duplicates(), on="ndc", how="left", indicator=True)
contract_join_fail = int((paid_join["_merge"] == "left_only").sum())

# -----------------------------
# Executive KPIs
# -----------------------------
period_first = monthly["service_month"].min()
period_last = monthly["service_month"].max()

total_net = float(monthly["net_rebate_accrual"].sum())
total_gross = float(monthly["gross_rebate_accrual"].sum())
total_admin = float(monthly["admin_fee"].sum())

total_cash = float(recon["cash_received"].sum())
open_balance = float(recon["variance"].sum())
collected_rate = (total_cash / total_net) if total_net else 0.0

var_tbl = (
    recon.groupby("variance_driver", as_index=False)
         .agg(total_variance=("variance", "sum"), rows=("variance", "count"))
)
var_tbl["total_variance"] = var_tbl["total_variance"].astype(float)
var_tbl = var_tbl.sort_values(by="total_variance", key=lambda s: s.abs(), ascending=False)

aging_tbl = (
    recon.groupby("aging_bucket", as_index=False)
         .agg(open_balance=("variance", "sum"), rows=("variance", "count"))
)
aging_tbl["open_balance"] = aging_tbl["open_balance"].astype(float)

top_mfr = (
    monthly.groupby("manufacturer", as_index=False)["net_rebate_accrual"]
          .sum()
          .sort_values("net_rebate_accrual", ascending=False)
          .head(5)
)
top_mfr["net_rebate_accrual"] = top_mfr["net_rebate_accrual"].astype(float)

# -----------------------------
# Build PDF (tight one page)
# -----------------------------
os.makedirs("outputs", exist_ok=True)
pdf_path = "outputs/Executive_OnePager_PBM_Rebate_Summary.pdf"

doc = SimpleDocTemplate(
    pdf_path,
    pagesize=pagesizes.letter,
    leftMargin=0.55 * inch,   # tighter
    rightMargin=0.55 * inch,
    topMargin=0.45 * inch,
    bottomMargin=0.45 * inch
)

styles = getSampleStyleSheet()
title_style = ParagraphStyle("TitleStyle", parent=styles["Title"], fontSize=16, leading=18, spaceAfter=4)
subtle_style = ParagraphStyle("Subtle", parent=styles["Normal"], textColor=colors.grey, fontSize=8.5, leading=10)
h_style = ParagraphStyle("Heading", parent=styles["Heading2"], fontSize=11, spaceBefore=4, spaceAfter=4)
mini_h = ParagraphStyle("MiniH", parent=styles["Heading3"], fontSize=9.5, spaceAfter=2)
kpi_label = ParagraphStyle("KpiLabel", parent=styles["Normal"], fontSize=8.5, textColor=colors.grey, leading=10)
kpi_value = ParagraphStyle("KpiValue", parent=styles["Normal"], fontSize=13, leading=14)

elements = []
elements.append(Paragraph("PBM Rebate Executive Summary (Mock Data)", title_style))
elements.append(Paragraph(f"Period: {period_first} to {period_last} • Generated: {datetime.today().strftime('%Y-%m-%d')}", subtle_style))
elements.append(Spacer(1, 0.06 * inch))
elements.append(HRFlowable(width="100%", thickness=1, color=colors.lightgrey))
elements.append(Spacer(1, 0.08 * inch))

# KPI block (more compact heights)
kpi_data = [
    [Paragraph("Net Rebate Accrued", kpi_label), Paragraph("Cash Received", kpi_label)],
    [Paragraph(money(total_net), kpi_value), Paragraph(money(total_cash), kpi_value)],
    [Paragraph("Open Balance (Accrual - Cash)", kpi_label), Paragraph("Collected to Date", kpi_label)],
    [Paragraph(money(open_balance), kpi_value), Paragraph(pct(collected_rate), kpi_value)],
]
kpi_tbl = Table(
    kpi_data,
    colWidths=[3.05 * inch, 3.05 * inch],
    rowHeights=[0.16*inch, 0.24*inch, 0.16*inch, 0.24*inch]
)
kpi_tbl.setStyle(TableStyle([
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("TOPPADDING", (0, 0), (-1, -1), 1),
]))
elements.append(kpi_tbl)
elements.append(Spacer(1, 0.06 * inch))

# Performance
elements.append(Paragraph("Performance", h_style))

perf_rows = [["Metric", "Value"],
             ["Gross Rebate Accrued", money(total_gross)],
             ["Admin Fee", money(total_admin)],
             ["Net Rebate Accrued", money(total_net)]]
perf_tbl = Table(perf_rows, colWidths=[2.7*inch, 1.15*inch])
perf_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ("LINEBELOW", (0, 0), (-1, 0), 1, colors.lightgrey),
    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("ALIGN", (1, 1), (1, -1), "RIGHT"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fbfbfb")]),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("TOPPADDING", (0, 0), (-1, -1), 2),
]))
elements.append(perf_tbl)

# Top manufacturers
elements.append(Spacer(1, 0.05 * inch))
elements.append(Paragraph("Top Manufacturers (Net Accrued)", mini_h))
top_rows = [["Manufacturer", "Net Accrued"]] + [[r["manufacturer"], money(r["net_rebate_accrual"])] for _, r in top_mfr.iterrows()]
top_tbl = Table(top_rows, colWidths=[2.7*inch, 1.15*inch])
top_tbl.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ("LINEBELOW", (0, 0), (-1, 0), 1, colors.lightgrey),
    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("ALIGN", (1, 1), (1, -1), "RIGHT"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fbfbfb")]),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("TOPPADDING", (0, 0), (-1, -1), 2),
]))
elements.append(top_tbl)

# Cash & Risk
elements.append(Spacer(1, 0.08 * inch))
elements.append(Paragraph("Cash & Risk", h_style))

elements.append(Paragraph("Variance Drivers", mini_h))
var_rows = [["Driver", "Total Variance", "Rows"]] + [
    [r["variance_driver"], money(float(r["total_variance"])), str(int(r["rows"]))] for _, r in var_tbl.iterrows()
]
var_table = Table(var_rows, colWidths=[2.05*inch, 1.25*inch, 0.55*inch])
var_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ("LINEBELOW", (0, 0), (-1, 0), 1, colors.lightgrey),
    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("ALIGN", (1, 1), (2, -1), "RIGHT"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fbfbfb")]),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("TOPPADDING", (0, 0), (-1, -1), 2),
]))
elements.append(var_table)

elements.append(Spacer(1, 0.05 * inch))
elements.append(Paragraph("Aging (Month-Based)", mini_h))
aging_order = ["0–30", "31–60", "61–90", "90+", "No Open Balance"]
aging_tbl2 = aging_tbl.copy()
aging_tbl2["aging_bucket"] = pd.Categorical(aging_tbl2["aging_bucket"], categories=aging_order, ordered=True)
aging_tbl2 = aging_tbl2.sort_values("aging_bucket")

aging_rows = [["Bucket", "Open Bal.", "Rows"]] + [
    [r["aging_bucket"], money(float(r["open_balance"])), str(int(r["rows"]))] for _, r in aging_tbl2.iterrows()
]
aging_table = Table(aging_rows, colWidths=[2.05*inch, 1.25*inch, 0.55*inch])
aging_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
    ("LINEBELOW", (0, 0), (-1, 0), 1, colors.lightgrey),
    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("ALIGN", (1, 1), (2, -1), "RIGHT"),
    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fbfbfb")]),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("TOPPADDING", (0, 0), (-1, -1), 2),
]))
elements.append(aging_table)

# Controls (single compact line + note)
elements.append(Spacer(1, 0.08 * inch))
elements.append(Paragraph("Controls (Leakage Checks)", h_style))

controls_line = (
    f"<b>Reversed:</b> {reversed_claims}  •  "
    f"<b>Missing/blank NDC:</b> {missing_ndc}  •  "
    f"<b>Paid no-contract join failures:</b> {contract_join_fail}"
)
elements.append(Paragraph(controls_line, ParagraphStyle("Ctl", parent=styles["Normal"], fontSize=9, leading=10)))
elements.append(Spacer(1, 0.04 * inch))
elements.append(Paragraph(
    "<i>Note: Figures are generated from mock data to demonstrate an end-to-end rebate accrual, reconciliation, and control workflow.</i>",
    subtle_style
))

doc.build(elements)
print(f"Executive PDF generated: {pdf_path}")
