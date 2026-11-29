# Credit Risk: Mortgage Portfolio Stress Test

*Self-study project (2025), built before my internship in credit risk.*

## Start here

- **What it is:** a simulated IFRS 9 stress test of a 10,000-loan synthetic mortgage book under a 15% house-price shock.
- **Method:** the shock raises loan-to-value (LTV); stressed PD and LGD are set from LTV rules; loans migrate between IFRS 9 stages; Expected Loss = PD × LGD × EAD, using 12-month PD for Stage 1, a 10-year lifetime PD for Stage 2 and PD = 1 for Stage 3.
- **Main result:** total Expected Loss rises from 27.4M to 133.0M (+386%). Holding stages fixed, the PD and LGD stress alone adds +52%; the rest comes from 2,364 loans migrating from Stage 1 to Stage 2 and switching to lifetime PD.
- **Run it:** `pip install -r requirements.txt && python mortgage_stress_test.py` (prints the summary table and writes `output/mortgage_stress_output.csv` and `output/el_by_stage.png`).

<img width="560" alt="Expected loss by IFRS 9 stage, baseline vs stressed" src="output/el_by_stage.png" />

All data is synthetic (fixed random seed), and the PD, LGD and stage-migration rules are illustrative, not calibrated to any real portfolio. The numbers show how the mechanics interact, not how a real bank's book would behave.

---

## Overview

This project shows how a 15% shock to the housing market translates into an increase in credit risk for a bank's mortgage portfolio. A Python script simulates 10,000 loans and models the downturn's impact on **PD**, **LGD** and **IFRS 9** loan staging. The core mechanism is the **Loan-to-Value (LTV)** ratio: the drop in house prices pushes loans towards zero or negative equity.

_IFRS 9 is the accounting standard that classifies loans into three stages (performing, underperforming and credit-impaired) and requires banks to recognise Expected Credit Losses for each stage (International Accounting Standards Board, IASB)._

## Results

| Metric (10,000 loans) | Baseline | Stressed | Change |
|---|---:|---:|---:|
| Mean LTV | 0.647 | 0.761 | +17.6% |
| Loans with LTV above 1.00 | 0% | 9.6% | |
| Mean 12-month PD | 0.0155 | 0.0210 | +35.8% |
| Mean LGD | 0.224 | 0.211 | -5.6% |
| Stage 1 / 2 / 3 loans | 9,012 / 795 / 193 | 6,648 / 3,159 / 193 | 2,364 move 1 → 2 |
| Total Expected Loss | 27.4M | 133.0M | +386% |
| EL as % of total balance | 0.93% | 4.54% | |

### Where the increase comes from

| Step | Stressed EL | Change vs baseline |
|---|---:|---:|
| Baseline | 27.4M | |
| Stressed PD and LGD, stages held at baseline | 41.6M | +52% |
| Plus stage migration (Stage 1 → 2, lifetime PD) | 133.0M | +334 pp more |
| **Total** | **133.0M** | **+386%** |

**Why the increase is large.** Migration does not just move a loan to a new label; it changes three inputs at once, and they multiply. For the 2,364 migrated loans, the 12-month PD rises from 1.6% to 3.7% on average because their stressed LTV is above 0.90, the PD horizon switches from 12 months to a 10-year lifetime (average lifetime PD 29.7%), and the bucketed stressed LGD averages 0.37 against 0.22 before. EL per migrated loan goes from about 1,300 to about 44,000, so the migrated loans (24% of the book) end up holding 79% of stressed EL.

**Sensitivity to the remaining-term assumption:** the total EL increase is +243% with a 5-year term, +386% with 10 years and +514% with 20 years.

### Interpretation

Once a loan is in the **underperforming stage**, the bank must recognise a **lifetime Expected Loss** instead of a 12-month one, using the PD over the remaining contractual life. This is why a modest housing shock produces a large change in total EL: the bank has to provision for the full, long-term risk of the asset. Stage 1 loans carry the smallest loss allowance of the three stages.

In practice, banks monitor early-warning signals for a **Significant Increase in Credit Risk (SICR)**, such as rising utilisation of credit lines, repeated payment deferrals or negative changes in employment. These trigger stage migrations. In the 2008-2009 housing crisis, property prices fell sharply while unemployment rose; many mortgages did not immediately fall behind on payments, but their risk profile clearly increased. Under IFRS 9 today, this would trigger Stage 2 migration.

**LTV.** Every LTV rises by 1/0.85 - 1 = 17.6%. Baseline LTVs lie between 0.40 and 0.90, so after the shock loans that started above 0.85 go underwater (9.6% of the book). Banks typically track LTV at origination, currently (using an updated House Price Index for a **Point-in-Time** view of the collateral) and under stressed scenarios.

**LGD.** The average LGD falls slightly (0.224 to 0.211), but the two are defined differently: **baseline LGD is drawn at random** (uniform 5% to 40%), while **stressed LGD is assigned from LTV buckets**, so the comparison mixes two definitions rather than isolating the shock. LGD = 1 - recovery rate; real models include **forced-sale discounts**, **time in default** (foregone interest) and selling costs, which is why banks rarely recover a property's full market value.

**PD.** The average 12-month PD rises by 36%. Only loans whose stressed LTV exceeds 0.90 are affected (doubled or tripled), so the effect is concentrated in the highest-LTV quarter of the book. Real PD models are statistical, using borrower data such as income, employment status and interest rates, and banks weight several macro scenarios (for example baseline 60%, adverse 30%, severe 10%) to capture the non-linearity of credit risk.

## Improvements and real-world extensions

- **Calibration:** replace the illustrative rules with PD, LGD and SICR thresholds estimated from historical default and recovery data.
- **PD models:** **logistic regression** of a default indicator on debt-to-income, current LTV and interest-rate changes is a natural first step.
- **LGD models:** since LGD lies between 0 and 1, **beta regression** with LTV, time in default and selling costs as drivers.
- **Lifetime PD:** use each loan's actual remaining term, a PD term structure instead of a constant annual PD, and discounting at the effective interest rate.
- **Scenarios:** weight baseline, adverse and severe scenarios as described above to produce a probability-weighted EL.
- **Dashboard:** I built a Looker Studio dashboard on an earlier version of this model. A fuller version could add stage-migration flow charts and regional maps if regional HPI data were integrated.

## Model methodology

### Initial portfolio

- **Property value:** original value uniform between 100k and 700k; current value = original value × uniform(0.95, 1.30).
- **Baseline LTV:** uniform between 0.40 and 0.90.
- **Current balance (EAD):** baseline LTV × current property value. Exposure at Default is taken to be the current balance.
- **Days past due (DPD):** 0 (75%), 10 (10%), 20 (5%), 40 (5%), 70 (3%), 120 (2%).
- **12-month PD:** uniform between 0.1% and 3%, a rough range for prime mortgages.
- **Baseline LGD:** uniform between 5% and 40% (random, not linked to LTV).

### Initial IFRS 9 stages

- Stage 1: DPD < 30
- Stage 2: 30 ≤ DPD < 90
- Stage 3: DPD ≥ 90

### House-price shock and stressed LGD

Property values are multiplied by 0.85 and LTV = balance / property value is recalculated. Stressed LGD is assigned by bucket:

- LGD = 0.05 if stressed LTV < 0.60
- LGD = 0.15 if 0.60 ≤ stressed LTV < 0.80
- LGD = 0.30 if 0.80 ≤ stressed LTV < 1.00
- LGD = 0.50 if stressed LTV ≥ 1.00 (underwater)

### Stressed PD (based on stressed LTV)

- PD × 3 if stressed LTV > 1.00
- PD × 2 if 0.90 < stressed LTV ≤ 1.00
- unchanged if stressed LTV ≤ 0.90

Stressed PD is capped at 1.

### Stage migration under stress

- DPD ≥ 90: Stage 3
- DPD ≥ 30, or stressed PD ≥ 2 × baseline PD: Stage 2
- otherwise: Stage 1

In practice, every loan with stressed LTV above 0.90 migrates on the PD criterion.

### Computing Expected Loss

EL = PD × LGD × EAD, with EAD = current balance. Baseline EL uses baseline PD, LGD and stage; stressed EL uses stressed PD, LGD and stage.

- **Stage 1:** 12-month PD.
- **Stage 2:** lifetime PD = 1 - (1 - PD<sub>12m</sub>)<sup>10</sup>.
- **Stage 3:** PD = 1 (defaulted), so EL = LGD × EAD.

**Assumption:** the data has no maturity field, so every loan is assumed to have 10 years remaining with a constant annual PD equal to its 12-month PD, and cash flows are not discounted. The term is set by `REMAINING_TERM_YEARS` at the top of the script.

To separate the two effects, the script also computes stressed EL with stressed PD and LGD but stages held at baseline; the difference from the full stressed EL is the effect of stage migration.
