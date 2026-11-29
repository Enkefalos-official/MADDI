# Fast simulator vs Gazebo

Five missions were flown in full Gazebo (rotor physics, real-time) and then
replayed in `fastsim_4400_missions_later.py` with the same village seed and the same failure.
Times are from the moment all drones had their plan.

| run | drones | failure | Gazebo: 90% / 99% / mission (s) | fast sim: 90% / 99% / mission (s) | difference at 99% |
|---|---|---|---|---|---|
| n2_nofail | 2 | none | 170 / 198 / 218 | 161 / 187 / 207 | +5.5% |
| n3_nofail | 3 | none | 118 / 136 / 160 | 112 / 129 / 152 | +5.0% |
| n5_nofail | 5 | none | 72 / 102 / 152 | 72 / 97 / 143 | +4.6% |
| n3_fail | 3 | drone 1 at 58 s | 158 / 194 / 222 | 150 / 184 / 210 | +5.5% |
| n5_fail | 5 | drone 2 at 78 s | 72 / 106 / 153 | 72 / 105 / 146 | +1.5% |

The fast simulator is consistently about **5% faster** than Gazebo. The
likely reason: in Gazebo the drone has to tilt to accelerate and its
velocity controller lags the 5 m/s command a little, especially at every
lane turn. The point-mass model in `fastsim_4400_missions_later.py` doesn't have that lag.

What this means for the results: absolute times in `results/summary.md`
are probably ~5% optimistic. The comparisons (more drones vs fewer,
takeover vs no takeover) are not affected, because the bias is the same in
every setting.

Survivor counts are not compared run by run: detection is random, and the
two simulators draw different random numbers.

Gazebo result files: `gazebo_runs/`. Re-run with:

```bash
python3 experiments/calibrate.py experiments/gazebo_runs/*.json
```
