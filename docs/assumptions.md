# Simulation assumptions

Every parameter of the calibrated scenarios ([simulation.md](simulation.md)). The values live in `config/simulation.yaml` (`calibrated`) and `config/speeds.yaml`.

- **Sourced:** taken from a published source; URLs in [evidence.md](evidence.md).
- **Derived:** calculated from sourced values; the calculation is shown.
- **Assumption:** a guess, with the reason. Please challenge these first.

| Parameter | Value | Status | Reason |
|---|---|---|---|
| Incidents per day on the corridor | 2.14 | Derived | (Khurda 1,189 + Cuttack 855 police-reported accidents in 2024) × 38.4% ÷ 366 days. 38.4% = 2,358 of Odisha's 6,142 road deaths in 2024 were on National Highways. It stands in for the corridor's share of accidents, for which no figure was found. Too high because the two districts have other National Highways, and because the national share of accidents (31.0%) is below the share of deaths; too low because many crashes are never reported. |
| Where incidents happen | uniform along the fastest road from Khandagiri to Jagatpur (36.3 km on the OSM graph) | Assumption | No openly licensed location-level data was found, so no black spots are modelled. |
| Time-of-day weights (3-hour intervals from 00:00) | 25,001 / 23,398 / 49,395 / 68,287 / 71,386 / 85,010 / 102,897 / 56,215 | Sourced | MoRTH 2024, Table 7.3, all India. No Odisha table was found. |
| Weekday or weekend difference | none | Assumption | No source found. |
| Priority mix | P1 30%, P2 50%, P3 20% | Assumption | Unchanged from the first experiment. |
| Fleet on the corridor | 10 available ambulances (seed data, invented bases) | Assumption | Khurda had 31 and Cuttack 28 ambulances of the 108 service in March 2022 (CAG), for whole districts and every kind of emergency. About one in six is taken as free for the corridor. NHAI's own highway ambulances are not in that count. |
| Fleet in "unit shortage" | 3 of the 10 | Assumption | A hard stress case. |
| Travel speed by road type, km/h | motorway 80, trunk 70, primary 55, secondary 45, tertiary 35, unclassified 30, residential 25, service 15; OSM `maxspeed` where tagged | Assumption | Static reference speeds in `config/speeds.yaml`. No measured speeds for this corridor were found. |
| Real driving time ÷ ETA | 0.9 to 1.3, uniform | Assumption | Spread around the static ETA. |
| the same at night / in heavy rain | 1.1 to 1.6 / 1.2 to 1.8 | Assumption | Slower driving; no source for the size. |
| Call handling (operator) | 40 to 120 s, uniform | Split is an assumption | Together with the next two rows the mean is 212 s = 3.53 min, the published mean from call to departure of the Maharashtra 108 service. |
| Crew answers a dispatch | lognormal, median 30 s, sigma 0.6 | Split is an assumption | See above. |
| Crew turnout | lognormal, median 85 s, sigma 0.5 (night 130 s) | Split is an assumption | See above. **Possibly far too fast:** in Karnataka the CAG's GPS analysis found departure within 1 minute in 15% of cases and after more than 10 minutes in about 60%. |
| Crew never answers | 15% of dispatches | Assumption | No field data. This drives the ownership result; see [simulation_sensitivity.md](simulation_sensitivity.md). |
| GPS fresh / stale / unavailable | 85 / 10 / 5% | Assumption | Unchanged from the first experiment. |
| Decision checks, RoadResQ only, non-P1 | 3 to 15 s | Measured | Browser walkthrough of the prototype (STATUS.md, P4). Counts against RoadResQ. |
| Time on scene | 480 to 975 s, uniform | Mean sourced | Mean 12.12 min (Maharashtra 108). The spread is an assumption. |
| Operator contacts a facility, RoadResQ only | 20 to 60 s | Assumption | Starts when the crew is on scene; the app allows it earlier. |
| Hospital answers | lognormal, median 90 s, sigma 0.6 | Assumption | Same draw for every policy. No source found. |
| Hospital refuses | 10% of requests | Assumption | Same draw for every policy. Refusals are documented (evidence.md), their rate is not. The last remaining hospital never refuses. |
| Handover at the hospital | 400 to 900 s, uniform | Mean sourced | Mean 10.85 min (Maharashtra 108). The spread is an assumption. |
| Reaction after a missed limit, RoadResQ | reassign 15 s after the 60 s limit; override the filters after 120 s without an eligible unit | Assumption | Unchanged from the first experiment. |
| Silent crew in the baselines | the unit counts as busy for 30 min, the incident stays without an owner | Assumption | Unchanged. Real services have callers who ring again. |

## Not modelled
Other patients using the ambulances, traffic, several patients per crash, shift changes, lost messages, hospitals that never answer.
