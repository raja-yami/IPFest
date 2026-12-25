# Appendix 3. Data filtering and worked example

Source: Volve field data set (Equinor, 2018), five wells, daily production data.

**Table A3.1. Data filtering, 15,634 to 7,334 well-days (13 Feb 2008 to 16 Sep 2016)**

| Filter step | Rows left | Rows removed |
| --- | --- | --- |
| Raw daily data | 15,634 | n/a |
| Production rows only | 9,161 | 6,473 |
| At least 20 on-stream hours | 7,459 | 1,702 |
| Remove well F-5 (short history) | 7,339 | 120 |
| Remove missing values | 7,336 | 3 |
| Remove non-positive choke, pressure, or oil values | **7,334** | 2 |

**Table A3.2. Worked example, well F-14, tested 27 May 2010, estimated 28 June 2010**

Physics rate: q̂ = qₜₑₛₜ × (Cₜ / Cₜₑₛₜ) × √(ΔPₜ / ΔPₜₑₛₜ)

| Quantity | Test day (27 May 2010) | Estimate day (28 June 2010) |
| --- | --- | --- |
| Choke opening | 71.18% | 59.60% |
| Choke pressure drop | 13.18 bar | 17.53 bar |

| Result | Value |
| --- | --- |
| Tested oil rate | 2,755.10 Sm³/d |
| Physics estimate | 2,660.57 Sm³/d |
| Actual oil rate | 2,380.72 Sm³/d |
| Error of physics estimate | 11.75% |
| Error if the tested rate is held constant | 15.73% |

Note: Computed using full unrounded input precision (using rounded table values yields 2,660.47 Sm³/d).
