"""
01_generate_data.py
Digital Payments & Customer Behaviour Analytics - Bank of America (practice project)
Author: Biswajyoti Chakraborty

Generates a fully simulated dataset for one calendar year (2025):
  customers.csv     ~5,000 rows
  channels.csv      4 rows
  transactions.csv  ~60,000 rows
  nudges.csv        8,000 rows

All data is synthetic. It is not Bank of America data and the project is not
affiliated with Bank of America.

Run in Google Colab:
    !pip install faker
    !python 01_generate_data.py
The random seed is fixed (SEED = 42), so every run gives the same numbers.
"""

import os
import numpy as np
import pandas as pd
from faker import Faker

SEED = 42
rng = np.random.default_rng(SEED)
fake = Faker("en_US")
Faker.seed(SEED)

OUT_DIR = "data"
os.makedirs(OUT_DIR, exist_ok=True)

N_CUSTOMERS = 5000
N_NUDGES = 8000
YEAR_START = pd.Timestamp("2025-01-01")
N_DAYS = 365
DAYS = pd.date_range(YEAR_START, periods=N_DAYS, freq="D")

# ---------------------------------------------------------------------------
# 1. Reference data: channels and regions
# ---------------------------------------------------------------------------
channels = pd.DataFrame({
    "channel_id": [1, 2, 3, 4],
    "channel_name": ["P2P Transfer", "Card", "Bill Pay", "Mobile Wallet"],
    "launch_date": ["2017-06-12", "2010-01-01", "2012-03-15", "2019-09-01"],
})
CH_NAMES = channels["channel_name"].tolist()

REGIONS = {
    "Northeast": ["NY", "NJ", "MA", "PA", "CT"],
    "Southeast": ["FL", "GA", "NC", "SC", "VA"],
    "Midwest":   ["IL", "OH", "MI", "MN", "MO"],
    "Southwest": ["TX", "AZ", "NM", "OK", "NV"],
    "West":      ["CA", "WA", "OR", "CO", "UT"],
}
REGION_W = [0.22, 0.24, 0.17, 0.17, 0.20]

AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55+"]
AGE_W = [0.14, 0.27, 0.24, 0.18, 0.17]

# Channel preference by age band (P2P, Card, Bill Pay, Mobile Wallet)
AGE_CH_PREF = {
    "18-24": [0.38, 0.27, 0.05, 0.30],
    "25-34": [0.32, 0.30, 0.13, 0.25],
    "35-44": [0.25, 0.34, 0.23, 0.18],
    "45-54": [0.20, 0.36, 0.32, 0.12],
    "55+":   [0.12, 0.38, 0.43, 0.07],
}

# Monthly activity multiplier by age band (younger = more frequent, smaller payments)
AGE_ACTIVITY = {"18-24": 1.15, "25-34": 1.20, "35-44": 1.00, "45-54": 0.90, "55+": 0.75}

TIERS = ["Core", "Preferred", "Premium"]
TIER_W = [0.62, 0.28, 0.10]
TIER_ACTIVITY = {"Core": 0.90, "Preferred": 1.15, "Premium": 1.35}

# ---------------------------------------------------------------------------
# 2. Customers
# ---------------------------------------------------------------------------
# Sign-ups are spread over the year with more in the first half, so the
# active base grows month by month.
month_w = np.array([14, 12, 11, 10, 9, 8, 8, 7, 6, 6, 5, 4], dtype=float)
month_w = month_w / month_w.sum()
signup_month = rng.choice(12, size=N_CUSTOMERS, p=month_w)
month_starts = pd.date_range(YEAR_START, periods=12, freq="MS")
month_len = np.array([pd.Period(m, "M").days_in_month for m in month_starts])
signup_day_idx = np.array([
    (month_starts[m] - YEAR_START).days + rng.integers(0, month_len[m])
    for m in signup_month
])

age_band = rng.choice(AGE_BANDS, size=N_CUSTOMERS, p=AGE_W)
region = rng.choice(list(REGIONS.keys()), size=N_CUSTOMERS, p=REGION_W)
state = np.array([rng.choice(REGIONS[r]) for r in region])
tier = rng.choice(TIERS, size=N_CUSTOMERS, p=TIER_W)

# Each customer gets a personal channel mix around their age-band preference
ch_pref = np.vstack([rng.dirichlet(np.array(AGE_CH_PREF[a]) * 12) for a in age_band])

# Base monthly transaction rate (log-normal: most people moderate, a few heavy)
base_monthly = rng.lognormal(mean=np.log(1.25), sigma=0.75, size=N_CUSTOMERS)
base_monthly *= np.array([AGE_ACTIVITY[a] for a in age_band])
base_monthly *= np.array([TIER_ACTIVITY[t] for t in tier])
base_monthly = np.clip(base_monthly, 0.3, 25)

# Churn: some customers stop using digital payments during the year
churn_prob = np.where(tier == "Premium", 0.18, np.where(tier == "Preferred", 0.25, 0.34))
will_churn = rng.random(N_CUSTOMERS) < churn_prob
life_days = rng.integers(45, 300, size=N_CUSTOMERS)
churn_day_idx = np.where(will_churn, signup_day_idx + life_days, 10_000)

customers = pd.DataFrame({
    "customer_id": [f"C{100001 + i}" for i in range(N_CUSTOMERS)],
    "first_name": [fake.first_name() for _ in range(N_CUSTOMERS)],
    "signup_date": DAYS[signup_day_idx].strftime("%Y-%m-%d"),
    "age_band": age_band,
    "state": state,
    "region": region,
    "segment_tier": tier,
})

# ---------------------------------------------------------------------------
# 3. Nudges (in-app assistant messages)
# ---------------------------------------------------------------------------
NUDGE_TYPES = ["Bill due reminder", "Send money tip", "Wallet setup prompt", "Spending insight"]
n_cust = rng.integers(0, N_CUSTOMERS, size=N_NUDGES)
gap = rng.integers(5, 330, size=N_NUDGES)
nudge_day = np.minimum(signup_day_idx[n_cust] + gap, N_DAYS - 31)
valid = nudge_day > signup_day_idx[n_cust]
nudge_day = np.where(valid, nudge_day, signup_day_idx[n_cust] + 1)
opened = rng.random(N_NUDGES) < 0.52

nudges = pd.DataFrame({
    "nudge_id": [f"N{500001 + i}" for i in range(N_NUDGES)],
    "customer_id": customers["customer_id"].values[n_cust],
    "sent_date": DAYS[np.minimum(nudge_day, N_DAYS - 1)].strftime("%Y-%m-%d"),
    "nudge_type": rng.choice(NUDGE_TYPES, size=N_NUDGES),
    "opened_flag": opened.astype(int),
})

# Activity boost matrix: opened nudge = x1.45 for 30 days, unopened = x1.05
boost = np.ones((N_CUSTOMERS, N_DAYS))
for c, d, o in zip(n_cust, nudge_day, opened):
    end = min(d + 30, N_DAYS)
    boost[c, d:end] = np.maximum(boost[c, d:end], 1.45 if o else 1.05)

# ---------------------------------------------------------------------------
# 4. Daily transaction counts
# ---------------------------------------------------------------------------
day_idx = np.arange(N_DAYS)
dow = DAYS.dayofweek.values
month = DAYS.month.values
day_mult = np.ones(N_DAYS)
day_mult[dow >= 5] *= 1.18          # weekends busier
day_mult[month == 11] *= 1.10        # November shopping
day_mult[month == 12] *= 1.28        # December holiday peak
day_mult[month == 2] *= 0.93         # quieter February

active = (day_idx[None, :] >= signup_day_idx[:, None]) & (day_idx[None, :] < churn_day_idx[:, None])
# Activity fades in the 60 days before a customer churns (an early warning sign)
days_to_churn = churn_day_idx[:, None] - day_idx[None, :]
fade = np.where((days_to_churn > 0) & (days_to_churn <= 60), 0.35 + 0.65 * days_to_churn / 60, 1.0)

lam = (base_monthly[:, None] / 30.0) * day_mult[None, :] * boost * fade * active
counts = rng.poisson(lam)

cust_idx, d_idx = np.nonzero(counts)
reps = counts[cust_idx, d_idx]
cust_idx = np.repeat(cust_idx, reps)
d_idx = np.repeat(d_idx, reps)
n_txn = len(cust_idx)

# ---------------------------------------------------------------------------
# 5. Transaction attributes
# ---------------------------------------------------------------------------
# Channel: sample from each customer's own preference vector
u = rng.random(n_txn)
cum = np.cumsum(ch_pref[cust_idx], axis=1)
ch_i = (u[:, None] > cum).sum(axis=1)
ch_i = np.minimum(ch_i, 3)
channel = np.array(CH_NAMES)[ch_i]

# Amount (USD) by channel, log-normal
amt_mu = np.log(np.array([85.0, 52.0, 138.0, 31.0]))[ch_i]
amt_sd = np.array([0.80, 0.85, 0.55, 0.70])[ch_i]
amount = np.round(rng.lognormal(amt_mu, amt_sd), 2)
amount = np.clip(amount, 1.00, 4999.00)
amount = np.where(month[d_idx] == 12, np.round(amount * 1.12, 2), amount)

CATS = {
    "P2P Transfer": (["Person-to-Person"], [1.0]),
    "Card": (["Grocery", "Dining", "Fuel", "Retail", "Travel", "Entertainment"],
             [0.27, 0.22, 0.14, 0.20, 0.07, 0.10]),
    "Bill Pay": (["Utilities", "Telecom", "Insurance", "Credit Card Bill", "Rent"],
                 [0.30, 0.22, 0.16, 0.20, 0.12]),
    "Mobile Wallet": (["Dining", "Retail", "Transit", "Grocery", "Entertainment"],
                      [0.30, 0.25, 0.15, 0.20, 0.10]),
}
merchant_category = np.empty(n_txn, dtype=object)
for name, (cats, w) in CATS.items():
    m = channel == name
    merchant_category[m] = rng.choice(cats, size=m.sum(), p=w)

# Device
device = np.where(
    channel == "Bill Pay",
    rng.choice(["Web", "iOS", "Android"], size=n_txn, p=[0.50, 0.28, 0.22]),
    rng.choice(["iOS", "Android", "Web"], size=n_txn, p=[0.50, 0.38, 0.12]),
)

# Status and failure reason
fail_p = np.array([0.030, 0.042, 0.022, 0.058])[ch_i]        # Mobile Wallet fails most
fail_p = fail_p * np.where(device == "Android", 1.30, 1.0)    # older Android builds
fail_p = fail_p * np.where(amount > 500, 1.80, 1.0)           # large payments flagged more
r = rng.random(n_txn)
is_bad = r < fail_p
status = np.where(is_bad, np.where(rng.random(n_txn) < 0.45, "Failed", "Declined"), "Success")

failure_reason = np.full(n_txn, "", dtype=object)
failed = status == "Failed"
declined = status == "Declined"
# Technical failures: recipient errors only exist for P2P and Bill Pay;
# card and wallet payments fail at the merchant terminal instead
has_recipient = np.isin(channel, ["P2P Transfer", "Bill Pay"])
m1 = failed & has_recipient
m2 = failed & ~has_recipient
failure_reason[m1] = rng.choice(
    ["Network Timeout", "Incorrect Recipient Details", "App Error"],
    size=m1.sum(), p=[0.50, 0.30, 0.20])
failure_reason[m2] = rng.choice(
    ["Network Timeout", "Merchant Terminal Error", "App Error"],
    size=m2.sum(), p=[0.50, 0.30, 0.20])
failure_reason[declined] = rng.choice(
    ["Insufficient Funds", "Fraud Check Decline", "Limit Exceeded"],
    size=declined.sum(), p=[0.52, 0.30, 0.18])

# Timestamp: day + time of day (peaks at lunch and evening)
hour_w = np.array([1, 1, 1, 1, 1, 2, 3, 5, 6, 6, 6, 7, 9, 8, 6, 6, 6, 7, 9, 9, 8, 6, 4, 2], dtype=float)
hour = rng.choice(np.arange(24), size=n_txn, p=hour_w / hour_w.sum())
minute = rng.integers(0, 60, size=n_txn)
second = rng.integers(0, 60, size=n_txn)
ts = DAYS[d_idx] + pd.to_timedelta(hour, "h") + pd.to_timedelta(minute, "m") + pd.to_timedelta(second, "s")

transactions = pd.DataFrame({
    "customer_id": customers["customer_id"].values[cust_idx],
    "txn_ts": ts,
    "channel": channel,
    "merchant_category": merchant_category,
    "amount_usd": amount,
    "status": status,
    "failure_reason": failure_reason,
    "device": device,
}).sort_values("txn_ts").reset_index(drop=True)
transactions.insert(0, "txn_id", [f"T{1000001 + i}" for i in range(len(transactions))])
transactions["txn_ts"] = transactions["txn_ts"].dt.strftime("%Y-%m-%d %H:%M:%S")

# First channel used (a customer attribute derived from transactions)
first_ch = transactions.groupby("customer_id")["channel"].first()
customers["channel_first_used"] = customers["customer_id"].map(first_ch).fillna("No Transactions")

# ---------------------------------------------------------------------------
# 6. Save
# ---------------------------------------------------------------------------
customers.to_csv(f"{OUT_DIR}/customers.csv", index=False)
channels.to_csv(f"{OUT_DIR}/channels.csv", index=False)
transactions.to_csv(f"{OUT_DIR}/transactions.csv", index=False)
nudges.to_csv(f"{OUT_DIR}/nudges.csv", index=False)

print("customers   :", len(customers))
print("channels    :", len(channels))
print("transactions:", len(transactions))
print("nudges      :", len(nudges))
print("Files saved in ./data")
