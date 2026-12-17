"""
04_analysis.py
Python analysis that sits alongside the SQL KPI pack:
  1. Reconciles key numbers between Python (pandas) and SQL
  2. Builds RFM segments per customer
  3. Builds the cohort retention matrix
  4. Calculates nudge lift
  5. Saves clean extracts for Excel and Tableau
  6. Saves PNG charts to outputs/charts

Run (after 01, 02 and 03):  !python 04_analysis.py
"""

import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("outputs/charts", exist_ok=True)
os.makedirs("outputs/extracts", exist_ok=True)

SNAPSHOT = pd.Timestamp("2025-12-31")

cust = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
txn = pd.read_csv("data/transactions.csv", parse_dates=["txn_ts"])
nud = pd.read_csv("data/nudges.csv", parse_dates=["sent_date"])
ok = txn[txn["status"] == "Success"].copy()
ok["month"] = ok["txn_ts"].dt.to_period("M").astype(str)

# ---------------------------------------------------------------------------
# 1. Reconciliation: pandas vs SQL (all checks must say MATCH)
# ---------------------------------------------------------------------------
conn = sqlite3.connect("data/payments.db")
sql = lambda q: conn.execute(q).fetchone()[0]

checks = [
    ("Customer rows", len(cust), sql("SELECT COUNT(*) FROM customers")),
    ("Transaction rows", len(txn), sql("SELECT COUNT(*) FROM transactions")),
    ("Nudge rows", len(nud), sql("SELECT COUNT(*) FROM nudges")),
    ("Successful transactions", len(ok),
     sql("SELECT COUNT(*) FROM transactions WHERE status='Success'")),
    ("Total successful value (USD)", round(ok["amount_usd"].sum(), 2),
     round(sql("SELECT SUM(amount_usd) FROM transactions WHERE status='Success'"), 2)),
    ("December MAU", ok.loc[ok["month"] == "2025-12", "customer_id"].nunique(),
     sql("SELECT COUNT(DISTINCT customer_id) FROM transactions "
         "WHERE status='Success' AND strftime('%Y-%m', txn_ts)='2025-12'")),
    ("Failed + declined transactions", int((txn["status"] != "Success").sum()),
     sql("SELECT COUNT(*) FROM transactions WHERE status<>'Success'")),
]
recon = pd.DataFrame(checks, columns=["control_metric", "python_value", "sql_value"])
recon["result"] = np.where(np.isclose(recon["python_value"].astype(float),
                                      recon["sql_value"].astype(float)), "MATCH", "MISMATCH")
print("\n=== Reconciliation ===")
print(recon.to_string(index=False))
recon.to_csv("outputs/extracts/reconciliation.csv", index=False)

# ---------------------------------------------------------------------------
# 2. RFM segmentation (same rules and tie-breaks as SQL Q15)
# ---------------------------------------------------------------------------
def ntile(order_df, n=5):
    """Replicates SQL NTILE(n): first (rows % n) groups get one extra row."""
    rows = len(order_df)
    q, r = divmod(rows, n)
    sizes = [q + 1 if i < r else q for i in range(n)]
    return np.repeat(np.arange(1, n + 1), sizes)

rfm = ok.groupby("customer_id").agg(
    last_txn=("txn_ts", "max"),
    frequency=("txn_id", "count"),
    monetary=("amount_usd", "sum"),
).reset_index()
rfm["recency_days"] = (SNAPSHOT - rfm["last_txn"].dt.normalize()).dt.days
rfm["monetary"] = rfm["monetary"].round(2)

rfm = rfm.sort_values(["recency_days", "customer_id"], ascending=[False, True])
rfm["R"] = ntile(rfm)
rfm = rfm.sort_values(["frequency", "customer_id"])
rfm["F"] = ntile(rfm)
rfm = rfm.sort_values(["monetary", "customer_id"])
rfm["M"] = ntile(rfm)

def segment(row):
    r, f = row["R"], row["F"]
    if r >= 4 and f >= 4: return "Champions"
    if f >= 4 and r == 3: return "Loyal"
    if r >= 4 and f <= 3: return "Potential"
    if r <= 2 and f >= 3: return "At Risk"
    if r == 1 and f <= 2: return "Hibernating"
    return "Others"

rfm["segment"] = rfm.apply(segment, axis=1)
rfm = rfm.merge(cust[["customer_id", "age_band", "region", "segment_tier"]], on="customer_id")
rfm = rfm.sort_values("customer_id")
rfm.drop(columns="last_txn").to_csv("outputs/extracts/rfm_customers.csv", index=False)

seg = rfm.groupby("segment").agg(customers=("customer_id", "count"),
                                 total_value_usd=("monetary", "sum")).round(2)
seg = seg.sort_values("total_value_usd", ascending=False)
print("\n=== RFM segments ===")
print(seg.to_string())
at_risk_value = seg.loc["At Risk", "total_value_usd"]
print(f"K10 At-risk value: ${at_risk_value:,.2f}")

# ---------------------------------------------------------------------------
# 3. Cohort retention matrix
# ---------------------------------------------------------------------------
cust["cohort"] = cust["signup_date"].dt.month
act = ok[["customer_id"]].assign(active_m=ok["txn_ts"].dt.month).drop_duplicates()
act = act.merge(cust[["customer_id", "cohort"]], on="customer_id")
act["month_number"] = act["active_m"] - act["cohort"]
size = cust.groupby("cohort")["customer_id"].count()
mat = act.pivot_table(index="cohort", columns="month_number",
                      values="customer_id", aggfunc="nunique")
ret = (mat.div(size, axis=0) * 100).round(1)
ret.index = [f"2025-{m:02d}" for m in ret.index]
ret.to_csv("outputs/extracts/cohort_retention_matrix.csv")
long = ret.reset_index().melt(id_vars="index", var_name="month_number",
                              value_name="retention_pct").dropna()
long.columns = ["cohort_month", "month_number", "retention_pct"]
long.to_csv("outputs/extracts/cohort_retention_long.csv", index=False)
print("\n=== Cohort retention (%), first 4 cohorts ===")
print(ret.head(4).to_string())

# ---------------------------------------------------------------------------
# 4. Nudge lift
# ---------------------------------------------------------------------------
ok_sorted = ok[["customer_id", "txn_ts"]]
merged = nud.merge(ok_sorted, on="customer_id", how="left")
merged["hit"] = (merged["txn_ts"] > merged["sent_date"]) & \
                (merged["txn_ts"] < merged["sent_date"] + pd.Timedelta(days=31))
hit = merged.groupby("nudge_id")["hit"].any()
nud["active_30d"] = nud["nudge_id"].map(hit).astype(int)
lift_tbl = nud.groupby("opened_flag")["active_30d"].mean() * 100
lift = (lift_tbl[1] - lift_tbl[0]) / lift_tbl[0] * 100
print(f"\n=== Nudge lift ===\nOpened: {lift_tbl[1]:.1f}%  Not opened: {lift_tbl[0]:.1f}%  "
      f"Lift: {lift:.1f}%")

# ---------------------------------------------------------------------------
# 5. Extract for Tableau and Excel: one row per transaction with customer fields
# ---------------------------------------------------------------------------
tab = txn.merge(cust.drop(columns=["first_name", "cohort"]), on="customer_id", how="left")
tab = tab.merge(rfm[["customer_id", "segment"]].rename(columns={"segment": "rfm_segment"}),
                on="customer_id", how="left")
tab["rfm_segment"] = tab["rfm_segment"].fillna("No Successful Txn")
tab["is_success"] = (tab["status"] == "Success").astype(int)
tab.to_csv("outputs/extracts/tableau_transactions.csv", index=False)
print(f"\nTableau extract rows: {len(tab):,}")

# Customer status: one row per customer (all 5,000), with the dormancy flag (K9)
last_ok = ok.groupby("customer_id")["txn_ts"].max()
cs = cust[["customer_id", "signup_date", "age_band", "region", "segment_tier"]].copy()
cs["last_success_date"] = cs["customer_id"].map(last_ok).dt.strftime("%Y-%m-%d")
cs["eligible_90d"] = (cs["signup_date"] <= pd.Timestamp("2025-10-02")).astype(int)
recent = cs["customer_id"].map(last_ok) >= pd.Timestamp("2025-10-03")
cs["dormant_flag"] = ((cs["eligible_90d"] == 1) & ~recent).astype(int)
cs = cs.merge(rfm[["customer_id", "segment"]].rename(columns={"segment": "rfm_segment"}),
              on="customer_id", how="left")
cs["rfm_segment"] = cs["rfm_segment"].fillna("No Successful Txn")
cs["signup_date"] = cs["signup_date"].dt.strftime("%Y-%m-%d")
cs.to_csv("outputs/extracts/customer_status.csv", index=False)
print(f"Dormancy: {cs['dormant_flag'].sum()} of {cs['eligible_90d'].sum()} eligible "
      f"= {cs['dormant_flag'].sum() / cs['eligible_90d'].sum() * 100:.1f}%")

# Nudge outcomes: one row per nudge with the 30-day activity flag (K12)
nud_out = nud.copy()
nud_out["sent_date"] = nud_out["sent_date"].dt.strftime("%Y-%m-%d")
nud_out.to_csv("outputs/extracts/nudge_outcomes.csv", index=False)

# ---------------------------------------------------------------------------
# 6. Charts
# ---------------------------------------------------------------------------
NAVY, TEAL, GOLD, CORAL, GREY = "#1F3A5F", "#2A9D8F", "#E9A23B", "#D1495B", "#8D99AE"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 11})

def save(fig, name):
    fig.tight_layout()
    fig.savefig(f"outputs/charts/{name}.png", dpi=200)
    plt.close(fig)

mau = ok.groupby("month")["customer_id"].nunique()
labels = [pd.Period(m).strftime("%b") for m in mau.index]
fig, ax = plt.subplots(figsize=(7, 3.2))
ax.plot(labels, mau.values, color=NAVY, marker="o", lw=2)
for x, y in zip(labels, mau.values):
    ax.annotate(f"{y:,}", (x, y), textcoords="offset points", xytext=(0, 7),
                ha="center", fontsize=8)
ax.set_title("Monthly Active Users, 2025")
ax.set_ylabel("Customers")
ax.set_ylim(0, mau.max() * 1.18)
save(fig, "mau_trend")

val = ok.groupby("channel")["amount_usd"].sum().sort_values()
fig, ax = plt.subplots(figsize=(7, 2.8))
ax.barh(val.index, val.values / 1e6, color=[GREY, GOLD, TEAL, NAVY])
for i, v in enumerate(val.values / 1e6):
    ax.text(v + 0.03, i, f"${v:.2f}M", va="center", fontsize=9)
ax.set_title("Successful payment value by channel, 2025")
ax.set_xlabel("USD millions")
ax.set_xlim(0, val.max() / 1e6 * 1.2)
save(fig, "value_by_channel")

fr = txn.assign(bad=txn["status"] != "Success").groupby("channel")["bad"].mean().sort_values() * 100
fig, ax = plt.subplots(figsize=(7, 2.8))
ax.barh(fr.index, fr.values, color=[TEAL, TEAL, GOLD, CORAL])
for i, v in enumerate(fr.values):
    ax.text(v + 0.08, i, f"{v:.2f}%", va="center", fontsize=9)
ax.set_title("Failure rate (failed + declined) by channel")
ax.set_xlabel("% of all transactions")
ax.set_xlim(0, fr.max() * 1.2)
save(fig, "failure_by_channel")

fig, ax = plt.subplots(figsize=(7.2, 4.2))
data = ret.iloc[:, :12].values
im = ax.imshow(data, cmap="Blues", vmin=0, vmax=100, aspect="auto")
ax.set_xticks(range(data.shape[1]))
ax.set_xticklabels([f"M{i}" for i in range(data.shape[1])])
ax.set_yticks(range(len(ret.index)))
ax.set_yticklabels(ret.index)
for i in range(data.shape[0]):
    for j in range(data.shape[1]):
        if not np.isnan(data[i, j]):
            ax.text(j, i, f"{data[i, j]:.0f}", ha="center", va="center", fontsize=7,
                    color="white" if data[i, j] > 55 else "#222")
ax.set_title("Cohort retention % (sign-up month x months since sign-up)")
ax.set_xlabel("Months since sign-up")
ax.set_ylabel("Sign-up cohort")
ax.spines["left"].set_visible(False); ax.spines["bottom"].set_visible(False)
save(fig, "cohort_heatmap")

order = ["Champions", "Loyal", "Potential", "At Risk", "Hibernating", "Others"]
s2 = seg.reindex(order)
fig, ax = plt.subplots(figsize=(7, 3.0))
colors = [NAVY, TEAL, GOLD, CORAL, GREY, "#C9D1DC"]
ax.bar(s2.index, s2["total_value_usd"] / 1e6, color=colors)
for i, (v, c) in enumerate(zip(s2["total_value_usd"] / 1e6, s2["customers"])):
    ax.text(i, v + 0.05, f"${v:.2f}M\n{c:,} cust.", ha="center", fontsize=8)
ax.set_title("12-month value by RFM segment")
ax.set_ylabel("USD millions")
ax.set_ylim(0, s2["total_value_usd"].max() / 1e6 * 1.3)
save(fig, "rfm_segments")

fig, ax = plt.subplots(figsize=(5.5, 2.8))
grp = ["Not opened", "Opened"]
vals = [lift_tbl[0], lift_tbl[1]]
ax.bar(grp, vals, color=[GREY, TEAL], width=0.5)
for i, v in enumerate(vals):
    ax.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=9)
ax.set_ylim(0, 100)
ax.set_title("Customers transacting within 30 days of a nudge")
ax.set_ylabel("%")
save(fig, "nudge_lift")

print("\nCharts saved in outputs/charts/")
conn.close()
