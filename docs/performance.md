# Performance and failure tests

Measured on 2026-12-24 on one Windows 11 laptop (Intel family 6 model 170, 18 logical CPUs, 16.6 GB RAM, Python 3.12.10), with SQLite and one API process. The load generator ran on the same machine. **Tests with synthetic cases, not field data.**

## Load

`python scripts/load_test.py`: 50 signed-in users (20 operators, 20 crews, 8 hospital desks, 2 admins), each with the live stream open and reloading as the web app does. Every case is worked from report to closure, with shortened waits. The first minute of each step is not counted.

| Incidents per hour | Requests per s | Answer time p50 / p95, ms | Live message delay p50 / p95, ms | API, % of one core |
|---|---|---|---|---|
| 100 | 38 | 188 / 624 | 33 / 166 | 26 |
| 250 | 83 | 433 / 980 | 70 / 428 | 69 |
| 500 | 92 | **1,660 / 3,273** | **688 / 2,074** | 103 |

- 56,032 requests, 0 errors. All 59 cases were closed, and the record passed the integrity check.
- API memory: 235 MB at the start, 292 MB at most. Whole-run growth is judged in the soak test.
- **500 incidents per hour is too much for this setup.** Nothing is lost, but the API uses a whole core and answers take seconds. The highest step measured with a p95 below 1 s is 250 per hour.
- Why: each change of a case makes every open operator, crew and hospital page ask again. The next step would be to send crews and hospitals only the messages about their own cases. More processes need a shared event bus and another database first.
- The steps are short (2 to 4 counted minutes). At 100 and 250 per hour most write endpoints have fewer than 10 samples, so their percentiles say little.

Raw data: `results/load_summary.json`, `results/load_endpoints.csv` (each endpoint), `results/load_samples.csv` (CPU and memory).

### Found and fixed by this test
- The API stood still with 50 open live streams: requests held connections and waited for threads, while threads waited for connections.
- The web app started a reload for every live message, also before the last one was answered. Reloads are now merged.

## Soak

Four hours at 60 incidents per hour with the same users: **running, no result yet.**

## Failure tests

`python scripts/failure_tests.py`, about 2 minutes: **33 of 33 checks passed.** Raw data: `results/failure_tests.csv`.

| Test | Result |
|---|---|
| API and its workers killed while a crew had not answered | Record unchanged, due time kept. The limit that passed meanwhile raised one alert after the restart; the crew could go on. Restart took 8.7 s |
| Background workers off, then on | No alert while off (**nobody is warned of this**), one alert after the restart |
| 50 crews send 200 stored steps, API killed half way, all steps sent again | 80 requests without an answer were repeated. Each step is recorded once; the second replay added nothing |
| Database locked for 5 s | Reading works; the new case waits and is saved after 5.2 s |
| Database locked for 33 s | Clear error (HTTP 503) after 33 s, nothing saved. Sending again gives exactly one case |
| Backup of the running server, restore into an empty folder | Same hash chain, limits continue, the record still refuses deletion |

The network loss was simulated by killing the server and resending in a script. It was not tested with real phones.

## Not tested
PostgreSQL (see [limitations.md](limitations.md)), Linux, several API processes, a full disk, a real network.
