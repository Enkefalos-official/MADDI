# MADDI

**A drone swarm that searches for survivors after an earthquake.**
Simulation, v0.3. ROS 2 Jazzy + Gazebo Harmonic.

Two test scenarios: a generated mountain village, and the real building
layout of Washington University's Danforth Campus.

![10 drones searching the WashU Danforth Campus scenario](media/campus.gif)

## Why

On 8 September 2023 an earthquake hit Al Haouz, Morocco. Many villages are on
mountain roads that were blocked, and rescuers often didn't know which
houses had people under them. A few drones flying over a village can tell
them where to dig first.

MADDI is that idea: several drones split a village between them, search it
from above, and send the positions of people they find to a ground station.
If one drone goes down, the others take over its part of the search.

This repository is the first step: the swarm logic, tested in simulation.

## What v0.1 does

- Generates a random village: houses, collapsed houses (rubble), 12 people.
- Flies N quadcopters in Gazebo (rotor physics, Gazebo's velocity controller).
- Splits the village into one strip per drone; each strip is flown in
  overlapping back-and-forth lanes from 15 m.
- A simulated detector decides whether a person under the camera is spotted
  (lower chance next to rubble).
- Heartbeats: a drone that goes silent for 2 s is declared lost, and its
  unfinished lanes are redistributed to the drones that will finish first.
- Logs coverage over time, every survivor found, and when.

What is **not** real yet is listed under [Limits](#limits).

## Scenarios

| | village | WashU campus |
|---|---|---|
| map | generated, 160 x 120 m | the whole Danforth Campus incl. the South 40: 142 campus buildings, 1,353 x 944 m |
| damage | ~35% of houses collapsed | 25% of buildings damaged (random per run) |
| people | 12 | 30 in the demo (20 in the experiments), 65% next to damaged buildings |
| flight | 15 m, 5 m/s | 35 m (above the roofs), 10 m/s |
| detection chance per pass | 95% open / 60% near rubble | 90% / 50% (higher = smaller in the image) |

**Where the campus comes from.** Overture Maps, release 2026-11-18.0
(buildings, land use, land cover, water and road layers, derived from
OpenStreetMap, ODbL). `scripts/prepare_campus.py` turns them into
`data/washu_campus.json` (campus buildings) and `data/meshes/*.obj`
(lawns, paths, roads, water, 1,374 trees, the neighbourhood buildings).
What is real: building outlines, roads, paths, water, and tree positions.
What is approximated: heights (34 buildings have none in the data and get
16 m), the colours (stone and brick tones, slate roofs, chosen by me, not
measured), and tree sizes. The earthquake and the damage are invented.

**The search painting.** While a drone is in its search band, the ground
it has covered is painted in that drone's colour, so in the video you can
watch the campus fill up. Display only: the coverage numbers come from the
coverage grid in `detector_is_anyone_there.py`, not from the paint.

**The drone model.** `scripts/make_drone_mesh.py` builds the shell; the
rest (gimbal camera, LiDAR, GNSS, searchlight, speaker, drop box with
first-aid kit, beacon, strobes) is drawn in `worldgen.frame_visuals()`.
These parts are visual: physically it is a 1.5 kg quadcopter, and only the
detector model decides what the camera "sees".

```bash
ros2 launch maddi swarm.launch.py scenario:=campus drones:=10 fail:=4@150 survivors:=30
```

**The rescue scene in the video is scripted.** With `assist:=true`, the
drone that finds the named survivor (survivor 0, placed in front of the
Sumers Welcome Center) leaves its lane, comes down to 4 m, holds for 10 s,
releases a 1 kg box that falls under Gazebo physics, then climbs back and
finishes its lanes. It is a demo behaviour I added for the film, not
something the swarm decides by itself, and it is off by default.

## Results: village

Fast simulator, 200 random villages per setting (village 160 x 120 m,
12 survivors, cruise 5 m/s). Full tables: `experiments/results/summary.md`.

| drones | time to search 99% | survivors located |
|---|---|---|
| 1 | 6.1 min | 80% |
| 3 | 2.1 min | 80% |
| 5 | 1.6 min | 91% |

**One drone lost mid-mission (random drone, random moment):**

| drones | area searched, no re-planning | with takeover | extra time |
|---|---|---|---|
| 3 | 85% | 100% | +67 s |
| 5 | 95% | 100% | +19 s |

Things I didn't expect:

1. **5 drones find more people than 4 or 6.** Not because of the number of
   drones: the strip width for 5 drones forces 3 lanes into 32 m, so passes
   overlap more and people next to rubble get a second look. Overlap
   matters as much as drone count.
2. **Doubling the drones does not halve the time** after about 3 drones:
   take-off, flying to the strip and returning home are the same for
   everyone.
3. **With 2 drones a failure is expensive** (+132 s): the one survivor has
   to cross the whole village to finish the other half.

![](experiments/results/fig1_search_time.png)
![](experiments/results/fig2_failure_coverage.png)
![](experiments/results/fig3_survivors_over_time.png)

## Results: WashU campus

Same code on the whole campus (1,353 x 944 m), 200 random damage patterns
per setting, fast simulator. Full tables: `experiments/results_campus/summary.md`.

| drones | time to search 99% | people located |
|---|---|---|
| 1 | 71 min | 70% |
| 3 | 24 min | 70% |
| 6 | 12.5 min | 72% |

**One drone lost mid-mission:**

| drones | area searched, no re-planning | with takeover | extra time |
|---|---|---|---|
| 3 | 84% | 100% | +8.4 min |
| 6 | 93% | 100% | +2.3 min |

What I take from it:

1. **Search time scales almost perfectly with the number of drones**
   (71 min / 6 = 11.9, measured 12.5), so the lane split wastes little.
2. **Takeover always brings the search back to 100%**, and costs less the
   more drones there are, because the lost lanes are shared out.
3. **Flying at 35 m costs people.** About 3 in 10 people are missed,
   mostly next to rubble (57% detection per pass there, against 93% in the
   open). A second low pass over damaged buildings is the next thing to try.
4. **The 5-drone effect I saw in the village is gone here.** On the smaller
   v0.2 campus map 5 drones found more people than 4 or 6; on the whole
   campus the difference is inside the noise. So it came from how the lanes
   happened to fit that map, not from something general.

The film run (10 drones, 30 people) took 14 min 38 s from take-off until
every drone had landed: 100% searched, 24 of 30 people located.

![](experiments/results_campus/fig1_search_time.png)
![](experiments/results_campus/fig2_failure_coverage.png)

**How the film is made.** Every shot comes from camera sensors recorded
in the same run (`chase:=8,b8,4,g,h,w,t`: a chase camera behind drones 8
and 4, drone 8's downward camera, two ground cameras next to survivor 0,
a wide view and a top view). `scripts/record_chase.py` saves each camera
with the simulation time of every frame, and `scripts/edit_film.py`
cuts them together and writes the captions from the coordinator's log.
The music is synthesised from scratch by `scripts/make_score.py`, timed to
the edit.
Nothing is animated by hand. The fast parts are sped up and say so (x4,
x10).

![3 drones in the village, one fails, the others take over](media/demo.gif)

## Checking the fast simulator

The fast simulator was checked against 5 full Gazebo missions on the same
villages. Gazebo is consistently about 5% slower (the real drone has to tilt
to speed up), so the times above are slightly optimistic; the comparisons
hold. Details: `experiments/calibration.md`.

## Run it

Needs Ubuntu 24.04 (or Windows 11 with WSL2 + Ubuntu 24.04),
[ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)
(`ros-jazzy-desktop`) and `ros-jazzy-ros-gz`.

```bash
mkdir -p ~/maddi_ws/src && cd ~/maddi_ws/src
git clone https://github.com/<you>/maddi.git
cd ~/maddi_ws && colcon build --symlink-install
source install/setup.bash

# 3 drones, drone 1 dies 60 s in
ros2 launch maddi swarm.launch.py drones:=3 fail:=1@60
```

Results go to `/tmp/maddi_out/run.json`.

Experiments (no ROS needed, just Python 3 + matplotlib):

```bash
cd ~/maddi_ws/src/maddi
python3 experiments/run_experiments.py           # village
python3 experiments/run_experiments.py campus    # WashU campus
```

## How it works

See [docs/how_it_works.md](docs/how_it_works.md).

```
maddi/
  worldgen_lets_build_a_world.py    village + drones -> Gazebo world
  campus_hello_washu.py             WashU campus: buildings, colours, damage, survivors
  planner_the_brain.py              sectors, lanes, re-assignment after a failure
  detector_is_anyone_there.py       simulated person detector + coverage map
  drone_agent_one_drone_one_job.py  ROS 2 node, one per drone
  coordinator_the_boss.py           ROS 2 node, ground station
  fastsim_4400_missions_later.py    same mission without Gazebo, for batch experiments
launch/swarm.launch.py
experiments/run_experiments.py
```

## Limits

- **Detector is simulated.** The 95% / 60% detection chances are
  assumptions. Next: run YOLOv8 on a real downward camera in Gazebo and on
  aerial datasets, and use its measured rates.
- **No PX4 yet.** Gazebo's velocity controller flies the drones. Next: PX4
  SITL with multiple vehicles, so the same code could fly real hardware.
- **Flat terrain, no wind, no battery model.** Buildings are visual only
  (drones fly above them; no collisions are checked). Trees are too: the
  low rescue hover is placed on the open side of the survivor by hand.
- **Perfect radio.** After an earthquake the network is often down. Next:
  drones that keep searching and share findings when they meet.
- **Equal strips.** The plan ignores where people are likely to be.
  Searching rubble first should find people sooner.

## Roadmap

- v0.2: downward camera + YOLOv8 in Gazebo, detection rates measured
- v0.3: PX4 SITL multi-vehicle
- v0.4: real map data of an Al Haouz village (the campus scenario is the
  test of that pipeline), comms loss

## Credits

Akram Hssaine (Kénitra, Morocco). Questions and criticism are welcome in the issues.

MIT license.
