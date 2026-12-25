# Which Well to Test Next? Uncertainty-Guided Virtual Flow Metering for Fields with Limited Well Tests

**Chamber:** 1

---

## Problem Identification, Objectives, and Scope

In many oilfields, wells share a few test separators, so each is tested only occasionally, in one Gulf of Mexico field as rarely as twice a year (Akhiiartdinov et al., 2023). At Langgak, Central Sumatra Basin, well production is back-allocated from well tests, yet economic and technical challenges prevent routine daily testing (Wicaksono et al., 2025). Holding the last tested rate constant misallocates production whenever choke or pressure changes. We aim to estimate well rates between tests and recommend which well to test next. The scope is five producing wells from the Volve field (Equinor, 2018).

## Current Workflow & Proposed ML Approach

The common workflow tests wells in a fixed rotation and holds each oil rate constant until the next test. It ignores daily choke and pressure data and gives every well equal priority.

We propose a five-step daily loop (Appendix 1):

1. **Physics rate.** Scale the last tested oil rate $q_{test}$ by choke opening $C$ and choke pressure drop $\Delta P$:

$$
\hat{q} = q_{test} \times \frac{C_t}{C_{test}} \times \sqrt{\frac{\Delta P_t}{\Delta P_{test}}}
$$

2. **ML uncertainty.** A Gaussian Process (GP), trained only on past tests, learns the gap between physics and measured rates and returns uncertainty $\sigma$, with GP uncertainty calibration (e.g., 90% interval coverage) as a hypothesis to be tested.
3. **Risk score.** Accumulate doubtful volume since the last test, using the GP-corrected rate $\hat{q}_{GP}$:

$$
R = \sum \sigma \times \hat{q}_{GP}
$$

4. **Selection.** Test the well with the highest $R$.
5. **Update.** Reset that well's score and retrain the GP.

For now, $\hat{q}_{GP}$ only feeds the risk score; it will replace the physics rate only if it lowers backtest error.

We compare against the common workflow and a simple rule without ML, which uses the physics rate and tests the well with the highest rate × days since its last test. The data are 7,334 quality-filtered well-days from 2008 to 2016 (Appendix 3).

## Expected Results and Preliminary Findings

We replayed Volve's history as if only one well could be tested every 6, 12, 20, or 30 days (Appendix 2). Error is the weighted absolute percentage error (WAPE) of daily oil rate.

- **Common workflow:** 9.50, 13.17, 15.43, and 19.62%.
- **Simple rule, no ML:** 7.94, 10.49, 12.68, and 16.09%, a 16–20% relative reduction.
- **ML-guided selection:** 7.81, 10.32, 13.33, and 16.01%, a 14–22% relative reduction.

Both reduce error by 14–22% versus the common workflow; ML-guided selection performs on par with the simple rule, so most gains come from physics scaling; results cover five Volve wells without leave-one-well-out or cross-field validation, so generalization is unproven. ML's small leads are not consistent when the first test day shifts. Replacing the physics rate with the GP-corrected rate raised error by 7–19%, so we keep the physics rate.

The expected product is a daily ranked list showing each well's estimated rate, uncertainty, and test priority. Our next goal is to make ML clearly outperform the simple rule by learning nonlinear choke behavior from more wells. We plan to test scalability on ManyWells, an open dataset of 2,000 simulated wells (Grimstad et al., 2026).

## Innovation and Impact

Virtual flow metering and automated test scheduling already exist separately; ExxonMobil schedules tests across more than 2,300 Permian wells (Karantinos et al., 2025). We connect them: the model's own uncertainty decides which well to test next. This addresses a known research need: quantifying uncertainty in virtual flow metering (Bikmukhametov & Jäschke, 2020). Engineers get a ranked daily test list and can override it. Operational impact is currently qualitative: translating error gaps into Sm³/d is left for future work. The design is modular: for wells with ESPs or rod pumps, a pump model replaces Step 1 while Steps 2–5 remain unchanged.

---

## Appendices

**Appendix 1. Five-step daily workflow**

![Five-step daily workflow](appendix1_pipeline.png)

The GP rate correction is currently switched off: $\hat{q}_{GP}$ is used only to compute the risk score, and the reported rate remains the physics rate.

**Appendix 2. Oil-rate error of each method at four test intervals**

![Oil-rate WAPE of each method](appendix2_wape.png)

**Appendix 3. Data filtering and worked example**

| Filter step | Rows left |
| --- | --- |
| Raw daily data | 15,634 |
| Production rows only | 9,161 |
| At least 20 on-stream hours | 7,459 |
| Remove well F-5 (short history) | 7,339 |
| Remove missing values | 7,336 |
| Remove non-positive choke, pressure, or oil values | 7,334 |

| Well F-14, tested 27 May 2010, estimated 28 June 2010 | Value |
| --- | --- |
| Tested oil rate | 2,755.10 Sm³/d |
| Physics estimate | 2,660.57 Sm³/d |
| Actual oil rate | 2,380.72 Sm³/d |
| Error of physics estimate | 11.75% |
| Error if the tested rate is held constant | 15.73% |

## References

Akhiiartdinov, A., Krier, B., Ibarra, R., Srinivasan, V., Norris, D., & Xie, L. (2023, May 1–4). *Hybrid physics-data virtual flow metering solution for production monitoring in an offshore oil field* (OTC-32505-MS) [Conference paper]. Offshore Technology Conference, Houston, TX, United States. https://doi.org/10.4043/32505-MS

Bikmukhametov, T., & Jäschke, J. (2020). First principles and machine learning virtual flow metering: A literature review. *Journal of Petroleum Science and Engineering, 184*, 106487. https://doi.org/10.1016/j.petrol.2019.106487

Equinor. (2018). *Volve field data set* [Data set]. https://www.equinor.com/energy/volve-data-sharing

Grimstad, B., Lundby, E., & Andersson, H. (2026). ManyWells: Simulation of multiphase flow in thousands of wells. *Geoenergy Science and Engineering, 257*, 214226. https://doi.org/10.1016/j.geoen.2025.214226

Karantinos, E., Yalala, A., Newlin, C. E., Banes, T. A., Manchanda, R., Adair, N., & Bass, J. (2025, November). *An integrated approach for scheduling and validation of steady-state production well tests in unconventional wells* (SPE-230051-MS) [Conference paper]. ADIPEC, Abu Dhabi, United Arab Emirates. https://doi.org/10.2118/230051-MS

Wicaksono, A., Suroso, A. I., & Hasanah, N. (2025). Daily production prediction model of oil wells using backpropagation neural network. *Jurnal Aplikasi Bisnis dan Manajemen (JABM), 11*(3), 804–817. https://doi.org/10.17358/jabm.11.3.804
