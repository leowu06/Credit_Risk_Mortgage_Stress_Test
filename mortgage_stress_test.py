from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUTPUT_DIR = Path(__file__).resolve().parent / "output"

# Assumption for lifetime EL (IFRS 9 Stage 2): every loan has a remaining term of
# REMAINING_TERM_YEARS and a constant annual PD equal to its 12-month PD, so
# lifetime PD = 1 - (1 - PD_12m) ** REMAINING_TERM_YEARS. No discounting.
REMAINING_TERM_YEARS = 10

n = 10000
np.random.seed(42)

df = pd.DataFrame({
    "loan_id": np.arange(n),
    "baseline_LTV": np.random.uniform(0.40, 0.90, n),      # balance is set from LTV below
    "original_property_value": np.random.uniform(100000, 700000, n),
    "days_past_due": np.random.choice([0,10,20,40,70,120], n,p=[0.75,0.1,0.05,0.05,0.03,0.02]),
    "baseline_pd_12m": np.random.uniform(0.001, 0.03, n),   # prime mortgages: 0.1% to 3%
    "baseline_LGD": np.random.uniform(0.05,0.4,n)
})

df["current_property_value"] = df["original_property_value"] * np.random.uniform(0.95, 1.30, n)
df["current_balance"] = df["baseline_LTV"] * df["current_property_value"]   # balance = LTV x current value

def determine_stage(row):
    dpd = row["days_past_due"]
    
    if dpd >= 90:
        return 3
    if dpd >= 30:
        return 2
    else:
        return 1

df["baseline_stage"] = df.apply(determine_stage, axis = 1)

stress_factor = 0.85
df["stress_property"] = df["current_property_value"]*stress_factor
df["stress_LTV"] = df["current_balance"]/df["stress_property"]

def LGD_from_LTV(row):
    ltv = row["stress_LTV"]

    conditions = [
        ltv < 0.6,
        (ltv >= 0.6) & (ltv < 0.8),
        (ltv >= 0.8) & (ltv < 1.0)
    ]

    choices = [0.05, 0.15, 0.30]

    return np.select(conditions, choices, default=0.50)

df["stress_LGD"] = df.apply(LGD_from_LTV, axis=1)

def stress_pd(row):
    pd = row["baseline_pd_12m"]
    ltv = row["stress_LTV"]
    if ltv > 1:
        return min(pd*3,1)
    if ltv > 0.9:
        return min(pd*2, 1)
    else:
        return pd
    
df["stress_pd"] = df.apply(stress_pd, axis = 1)

def migrate_stages(row):
    dpd = row["days_past_due"]
    pd = row["stress_pd"]
    if dpd>= 90:
        return 3
    if dpd >= 30 or pd >= 2*row["baseline_pd_12m"]:
        return 2
    else:
        return 1
    
df["stress_stage"] = df.apply(migrate_stages, axis = 1)

# Expected Loss = PD x LGD x EAD, with EAD = current balance.
# Stage 1 uses the 12-month PD, Stage 2 the lifetime PD, and Stage 3 (defaulted) PD = 1.
def lifetime_pd(pd_12m, years=REMAINING_TERM_YEARS):
    return 1 - (1 - pd_12m) ** years

def expected_loss(pd_12m, lgd, ead, stage):
    pd_used = np.select([stage == 3, stage == 2], [1.0, lifetime_pd(pd_12m)], default=pd_12m)
    return pd_used * lgd * ead

df["baseline_EL"] = expected_loss(df["baseline_pd_12m"], df["baseline_LGD"], df["current_balance"], df["baseline_stage"])
df["stress_EL"] = expected_loss(df["stress_pd"], df["stress_LGD"], df["current_balance"], df["stress_stage"])

# Decomposition: stressed PD and LGD but stages held at baseline, so the rest is due to stage migration
stress_EL_no_migration = expected_loss(df["stress_pd"], df["stress_LGD"], df["current_balance"], df["baseline_stage"]).sum()

OUTPUT_DIR.mkdir(exist_ok=True)
df.to_csv(OUTPUT_DIR / "mortgage_stress_output.csv", index=False)

# Summary
base_el, stress_el = df["baseline_EL"].sum(), df["stress_EL"].sum()
print(f"Loans: {n:,}   Remaining-term assumption for Stage 2 lifetime PD: {REMAINING_TERM_YEARS} years")
print(f"{'':22s}{'Baseline':>14s}{'Stressed':>14s}{'Change':>10s}")
for label, b, s_ in [
    ("Mean LTV", df["baseline_LTV"].mean(), df["stress_LTV"].mean()),
    ("Mean 12m PD", df["baseline_pd_12m"].mean(), df["stress_pd"].mean()),
    ("Mean LGD", df["baseline_LGD"].mean(), df["stress_LGD"].mean()),
]:
    print(f"{label:22s}{b:14.4f}{s_:14.4f}{s_ / b - 1:+10.1%}")
for st in (1, 2, 3):
    print(f"{'Stage ' + str(st) + ' loans':22s}{(df['baseline_stage'] == st).sum():14,d}{(df['stress_stage'] == st).sum():14,d}")
print(f"{'Total EL':22s}{base_el:14,.0f}{stress_el:14,.0f}{stress_el / base_el - 1:+10.1%}")
print(f"{'  of which PD/LGD':22s}{'':14s}{stress_EL_no_migration:14,.0f}{stress_EL_no_migration / base_el - 1:+10.1%}  (stages held at baseline)")
print(f"{'  of which migration':22s}{'':14s}{stress_el - stress_EL_no_migration:14,.0f}{(stress_el - stress_EL_no_migration) / base_el:+10.1%}  (Stage 1 -> 2 moves to lifetime PD)")

# Chart: total EL before and after stress, split by stage
fig, ax = plt.subplots(figsize=(7, 4.2))
colors = {1: "#4C78A8", 2: "#F58518", 3: "#B279A2"}
for i, (label, stage_col, el_col) in enumerate([("Baseline", "baseline_stage", "baseline_EL"),
                                                ("Stressed (-15% HPI)", "stress_stage", "stress_EL")]):
    bottom = 0.0
    for st in (1, 2, 3):
        v = df.loc[df[stage_col] == st, el_col].sum() / 1e6
        ax.bar(i, v, bottom=bottom, color=colors[st], width=0.55, label=f"Stage {st}" if i == 0 else None)
        bottom += v
    ax.text(i, bottom, f"{bottom:,.1f}M", ha="center", va="bottom")
ax.set_xticks([0, 1], ["Baseline", "Stressed (-15% HPI)"])
ax.set_ylabel("Total expected loss (millions)")
ax.set_title(f"Expected loss by IFRS 9 stage: {stress_el / base_el - 1:+.0%} under stress")
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUTPUT_DIR / "el_by_stage.png", dpi=150)
print(f"Saved {OUTPUT_DIR / 'mortgage_stress_output.csv'} and {OUTPUT_DIR / 'el_by_stage.png'}")
