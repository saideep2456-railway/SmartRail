# SmartRail

| **Name** | SAIDEEP NAIK |
|---|---|
| **USN** | 1BM25AI434 |

**Comparative Performance Analysis of Genetic Algorithm and Firefly Algorithm for Railway Train Scheduling Optimization**

An interactive simulation based on the Karwar–Goa section of the Konkan Railway. Two algorithms, written from scratch, solve the same problem: choose better departure times so that trains on a single track wait less and arrive with less delay.

> The stations are real. **All trains, names, times and delays are fictional experimental data**, not Indian Railways information.

## Start

### Windows

Double-click **`run_smartrail.bat`**. The first start installs the packages, so it needs internet and a few minutes.

Or use a terminal in this folder (Python 3.11 or newer):

```
pip install -r requirements.txt
streamlit run app.py
```

### macOS / Linux

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open http://localhost:8501. No account or paid service is needed. After installation everything works offline except the background of the geographical map.

### Windows blocks the packages

If you see "An Application Control policy has blocked this file", Windows 11 Smart App Control is stopping NumPy. `run_smartrail.bat` then uses Ubuntu (WSL) automatically, if WSL is installed. To install it, run `wsl --install -d Ubuntu-24.04` in an administrator terminal, restart, and run `wsl -- sudo apt install -y python3-venv` once.

## Two-minute demonstration

1. **Railway Corridor** – real stations, trains moving on one track.
2. **Initial Timetable** – click a train to see why it is late or in conflict.
3. **Live Optimization** – press Start and watch GA and FA improve the timetable.
4. **Train Animation** – trains run on the optimized timetable.
5. **Performance Analysis** – charts, 30 runs per algorithm, Mann–Whitney test.
6. **Optimized Solution & Final Verdict** – the winner, if the evidence supports one.

*Understand How It Works* explains everything in pictures.

## The model

- **Stations, south to north:** Karwar, Asnoti, Loliem, Canacona, Balli, Madgaon. Loliem is south of Canacona, so it comes first when travelling from Karwar.
- **Safety rule:** one train per single-track section, plus a safety gap (2 min; 3 min in Heavy Congestion). Trains wait and pass only at stations.
- **Dispatcher:** if several trains wait for a section, the higher priority goes first. Every timetable it produces is safe, and a separate validator checks the results again.
- **Decision:** one whole number per train, its departure change (−10 to +40 minutes by default).
- **Cost (lower is better):** 1 × delay + 0.5 × waiting + 10 × conflicts + 0.2 × completion time.

| | Genetic Algorithm | Firefly Algorithm |
|---|---|---|
| Idea | Good timetables are combined | Poor timetables move towards better ones |
| Steps | Tournament selection, uniform crossover, mutation, elitism | Brightness, distance, attraction, shrinking random step |
| Whole numbers | Genes are whole minutes | Unbiased random rounding after each move |

## Fair comparison

Both algorithms get the same trains, rules, cost and number of evaluations (30 × 81 = 2,430 per run). Each is run 30 times with different recorded seeds. Defaults come from testing 12 settings per algorithm with separate seeds (`tools/tune_defaults.py`).

**Score:** delay 35%, waiting 25%, completion 15%, execution time 10%, consistency 15%. Each metric becomes points first: 100 × better value ÷ own value. A winner needs a lead of at least 1 point **and** a significantly lower cost (Mann–Whitney, p < 0.05). Otherwise the result is reported as inconclusive.

## Measured sample results

Produced by `tools/run_all_experiments.py`; full data is in `sample_results/`.

| Scenario | Trains | Delay | Waiting | GA cost | FA cost | Test | GA score | FA score | Winner |
|---|---|---|---|---|---|---|---|---|---|
| Normal Operations | 6 | 118 → 71 | 118 → 18 | 119.9 | 116.2 | p = 0.013 | 89.2 | 93.3 | FA |
| High Train Density | 10 | 215 → 145 | 215 → 47 | 222.1 | 217.8 | p = 0.009 | 95.2 | 94.8 | Inconclusive |
| Heavy Congestion | 15 | 634 → 417 | 634 → 137 | 568.0 | 564.2 | p = 0.569 | 95.6 | 95.4 | Inconclusive |

Delay and waiting are in minutes: initial timetable → best optimized timetable. Costs are averages of 30 runs. Every final timetable has zero conflicts.

Costs, delays and waiting are the same on every run. Execution time depends on the computer, and it can shift the overall score slightly.

## Outputs

All pictures are in [`outputs/`](outputs). Numbers come from 30 runs per algorithm; full data is in [`sample_results/`](sample_results).

### Application

| | |
|---|---|
| **Control Centre** ![](outputs/01_control_centre.png) | **Railway corridor (real stations)** ![](outputs/02_railway_corridor_map.png) |
| **Initial timetable: 8 conflicts** ![](outputs/03_initial_timetable_conflicts.png) | **Live optimization: GA vs FA** ![](outputs/04_live_optimization.png) |
| **Train animation** ![](outputs/05_train_animation.png) | **Final verdict** ![](outputs/06_final_verdict.png) |

### Results

**Convergence:** best cost so far at each iteration (mean of 30 runs).
![Convergence](outputs/07_convergence.png)

**Final cost of all 30 runs:** each dot is one run.
![Final cost](outputs/08_final_cost_30_runs.png)

**Run time:** GA is about twice as fast.
![Run time](outputs/09_run_time.png)

**Train movement before and after optimization (6 trains):** waiting falls from 118 to 18 minutes and all conflicts disappear.
![Schedule](outputs/10_schedule_before_after.png)

**Parameter sensitivity:** GA changes little; FA depends strongly on the random step α.
![Sensitivity](outputs/11_parameter_sensitivity.png)

## Limitations

- Every station is assumed to have enough loop tracks for waiting trains.
- Running times are fixed, and distances are approximate.
- Delay is measured against the original plan. Part of the delay reduction comes from letting trains leave up to 10 minutes early. With no early departures, waiting still falls sharply but total delay barely improves. You can test this in Settings → Advanced settings.

## Tests

```
python -m pytest
```

46 tests cover station order, section occupancy (also minute by minute), arrival times, both algorithms, a known optimum, reproducibility, metrics, winner rules, charts, PDFs and the application pages.

## Folders

| Folder | Content |
|---|---|
| `railway/` | Stations, fictional trains, track, dispatcher, safety validator |
| `algorithms/` | Shared problem and cost, Genetic Algorithm, Firefly Algorithm |
| `simulation/` | Live engine, train movement, repeated experiments |
| `analysis/` | Metrics, statistics, verdict |
| `visualization/`, `views/` | Charts, animation, application pages |
| `reports/` | PDF reports |
| `data/` | Experiment history (SQLite) |
| `tools/` | Reproduce the tuning and the sample results |

## Station data source

Station order, coordinates and approximate distances: Wikipedia articles on [Konkan Railway](https://en.wikipedia.org/wiki/Konkan_Railway), [Karwar](https://en.wikipedia.org/wiki/Karwar_railway_station), [Asnoti](https://en.wikipedia.org/wiki/Asnoti_railway_station), [Loliem](https://en.wikipedia.org/wiki/Loliem_railway_station), [Canacona](https://en.wikipedia.org/wiki/Canacona_railway_station), [Balli](https://en.wikipedia.org/wiki/Balli_railway_station) and [Madgaon Junction](https://en.wikipedia.org/wiki/Madgaon_Junction_railway_station).
