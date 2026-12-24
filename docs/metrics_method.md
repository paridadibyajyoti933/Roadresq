# Metrics method

Two separate things. Do not mix them.

1. **Prototype measurements** (Analytics page, `/api/analytics/*`, `/api/metrics/latency`): read from the events, tasks and timings that the running app stored for synthetic incidents.
2. **Simulation experiment** (`simulator/experiment/run.py`, results in `simulator/results/`): a SimPy model that compares dispatch policies. It does not run through the API.

Neither is field data. Neither supports a claim about survival, real response times or real service levels.

## Simulation experiment

Run: `scripts/experiment.ps1` (or `.sh`), options `--seed`, `--incidents`, `--out`. The published run uses seed 2027 and 100 incidents.

### Policies
| Policy | Picks | Silent crew | GPS |
|---|---|---|---|
| BASELINE | closest idle unit by straight line | nobody notices | ignores its age |
| BASELINE_ROAD_ETA | closest idle unit by road ETA | nobody notices | ignores its age |
| ROADRESQ | app filters and scoring (`config/scoring.yaml`) | replaced 60 s after dispatch + 15 s reaction | drops units without a usable fix, penalises stale ones |

Every policy gets the same incidents, the same units, and the same random draws for crew behaviour, road and scene times. Routing, scoring function, weights and limits are the app's own code and config. The filter loop is a copy of the app's logic, not the same function, because the app's version needs the database.

### Assumptions (invented, set at the top of `run.py`; the silent rate in `config/simulation.yaml`)
- Incidents: Poisson, one per 12 min on average, at random road nodes. P1 30%, P2 50%, P3 20%.
- A crew never answers a dispatch with probability 15%. Otherwise it answers after a median of 25 s and departs after a median of 50 s.
- Units with a working feed are FRESH 85%, STALE 10% and UNAVAILABLE 5% of the time. A feed that is not fresh shows the unit's previous position.
- Driving takes the static-speed road ETA times 0.9 to 1.3. No traffic data.
- The patient goes to the nearest facility tagged TRAUMA_CENTRE (synthetic tags). Hospitals never reject.
- 15% of cases still have an unfinished step after the handover.
- With no eligible unit for 120 s, the RoadResQ operator overrides the filters.

### Definitions
- SLA percentages use **all** incidents. A step that never happened is a miss.
- Acknowledgement within 60 s counts from the **first** dispatch, so a reassignment cannot hide a slow start.
- Medians and p95 of acknowledgement and arrival cover only incidents that reached that step. Baseline medians look better than they are, because their stuck incidents are not in them.

### Result, seed 2027
| metric | BASELINE | BASELINE_ROAD_ETA | ROADRESQ |
|---|---|---|---|
| Incidents | 100 | 100 | 100 |
| Incidents stuck without an owner | 10 | 10 | 0 |
| Report to acknowledgement, median s (acknowledged only) | 63.9 | 66.3 | 73.6 |
| Report to acknowledgement, p95 s (acknowledged only) | 122.6 | 352.8 | 352.8 |
| Acknowledged within 5 min of the report, % of all | 87.0 | 85.0 | 93.0 |
| Report to arrival, median s (arrived only) | 1046.3 | 999.3 | 1043.3 |
| Report to arrival, p95 s (arrived only) | 2888.8 | 2909.5 | 2909.7 |
| Acknowledged within 60 s, % of all | 85.0 | 85.0 | 79.0 |
| Moving within 120 s, % of all | 90.0 | 90.0 | 99.0 |
| On scene within limit, % of all | 33.0 | 37.0 | 38.0 |
| Delivered within 60 min, % of all | 62.0 | 61.0 | 69.0 |
| Responding unit has the required capability, % | 83.3 | 86.7 | 97.0 |
| Responding unit chosen on a fresh GPS position, % | 66.7 | 71.1 | 77.0 |
| Stale or missing GPS flags raised | 0 | 0 | 214 |
| Cases with an unfinished step, kept open | 0 | 0 | 17 |
| Cases with an unfinished step, closed anyway | 15 | 15 | 0 |

Across seeds 1, 2, 3 and 2027:
- **Better with RoadResQ:** no incident stuck without an owner (baselines 10 to 23 of 100); acknowledged within 5 min for 93 to 98% of incidents (baselines 77 to 87%); capable unit for 97 to 99% (baselines 82 to 87%).
- **No gain or worse:** acknowledgement within 60 s of the first dispatch is 2 to 7 points lower than the straight-line baseline. Median acknowledgement is 5 to 10 s slower. Median arrival is about the same (seed 2027) or 14 to 24% slower than the straight-line baseline (seeds 1 to 3), because capable units are often farther away and all incidents are served. "On scene within limit" shows no consistent gain.

### Limits
- The gains on stuck incidents and unfinished cases follow from the design: the baselines have no timeout and no closure guard, as the brief defines them. In real operations callers ring again and supervisors step in, so a real baseline would do better than this one.
- The size of the gain depends on the assumed 15% silent rate. With no silent crews it disappears, and arrival stays slower: see [simulation_sensitivity.md](simulation_sensitivity.md) (30 seeds per setting, rates 0, 0.05, 0.15, 0.30).
- One city, 10 available units, 100 incidents per seed, no confidence intervals.

### Files
`summary.csv`, `incidents.csv` and the charts repeat exactly for the same seed. `latency.csv` holds wall-clock times of the routing search (cached and uncached calls together) and of the simulation's ranking step on the machine that ran it, so it differs every time.

## Prototype measurements
- **Waterfall:** time between state-change events of one incident. The stages add up to the total.
- **SLA pass rate:** met = done at or before the due time. Missed = the limit passed first, also if the step was dropped later. Steps still running inside the limit, and steps dropped before it, are not counted.
- **Acknowledgement delay:** from assignment to crew acknowledgement.
- **Correctly left open:** patient handed over, but the closure guard still lists a required task.
- **Event to dashboard:** browser time minus server publish time, one sample per 10 s at most. Valid only when both clocks agree (same machine).
- **Percentiles:** nearest rank, newest 5000 samples per measure.
- Simulated ambulances move in real time by default. In fast-forward mode (used by `scripts/demo`, 60 times) arrival and delivery figures are compressed; the shift report counts such cases separately.
