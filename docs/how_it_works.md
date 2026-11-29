# How MADDI v0.1 works

A walk through the code, file by file, in the order things happen in a run.

## 0. The big picture

```
 worldgen_lets_build_a_world.py ──> village.sdf + village.json (survivor ground truth)
                     │
                     ▼
               Gazebo (physics)  ◄──── ros_gz_bridge ────►  ROS 2
                                                          ┌─────────────┐
   /drone_i/gazebo/command/twist  ◄────────────────────── │ drone_agent │ x N
   /model/drone_i/odometry        ──────────────────────► │  (one per   │
                                                          │   drone)    │
                                                          └──────┬──────┘
                                         /maddi/status (heartbeat)│ ▲ /maddi/plan/drone_i
                                                                  ▼ │
                                                          ┌─────────────┐
                                                          │ coordinator │ ground station
                                                          └─────────────┘
```

Gazebo simulates the physics: rotors, thrust, gravity, the drone tilting to
move. ROS 2 is where my code runs. The bridge translates messages between
the two.

## 1. `worldgen_lets_build_a_world.py`: the village

- `build_village()` puts houses on an 8 x 6 grid with random jitter, like a
  douar. About 18 % of lots are empty (streets, courtyards) and about 35 % of
  houses are collapsed. A collapsed house is 4 tilted slabs (rubble).
- `place_survivors()` puts 12 people in the village. 60 % are next to a
  collapsed house, because that is where people get trapped. Each survivor is
  marked `near_rubble` true or false. This matters for detection (step 4).
- `quad_sdf()` writes one quadcopter: a 1.5 kg body, 4 rotors, and two
  Gazebo plugins:
  - `MulticopterMotorModel` turns a rotor speed into thrust and torque.
  - `MulticopterVelocityControl` is the inner flight controller. I send it a
    velocity ("go 5 m/s forward") and it works out the 4 rotor speeds.
    This is the job PX4 will do in the next version.
- The orange/cyan/pink square under each drone is only a display: it shows
  what the camera sees on the ground. It has no physics.
- The same `seed` always gives the same village. That makes runs repeatable,
  and lets me compare 1 vs 3 vs 5 drones on exactly the same village.

## 1b. `campus_hello_washu.py`: the WashU campus

The same mission on a real map. The steps, so you can explain them:

1. `data/washu_danforth.geojson` holds 80 building outlines, each a list of
   (longitude, latitude) corners, from Overture Maps (which takes them from
   OpenStreetMap).
2. `load()` turns degrees into metres around the centre of the box:
   one degree of latitude is about 111,320 m; one degree of longitude is
   that times cos(latitude), about 86,960 m in St. Louis.
3. Each outline becomes a Gazebo `<polyline>`: the outline pushed up to the
   building's height (15 m when the data has none).
4. `scenario()` uses the seed to damage about a quarter of the buildings
   (lower walls plus slabs of debris) and to place 20 people: 65% just
   outside the walls of damaged buildings (`_edge_point`), the rest in open
   ground. `inside()` is the classic ray-casting test: draw a line from the
   point to the right and count how many walls it crosses; odd = inside.
5. Person 0 is always the same: "Akram", in front of the Sumers Welcome
   Center, where campus visits check in.
6. `FLIGHT` sets 35 m and 8 m/s. Higher means a wider camera footprint
   (2 x 35 x tan 30 = 40 m) but each person is smaller in the image, so the
   detection chances are set lower. The planner, detector, agents and fast
   simulator all read these values from the world's meta file.

## 2. `planner_the_brain.py`: who searches where

No ROS in this file, so the Gazebo nodes and the fast simulator share it.

- `swath()`: the camera looks straight down with a 60° field of view. At
  15 m that covers `2 * 15 * tan(30°) = 17.3 m` of ground.
- `lane_spacing()`: lanes are 20 % closer than the swath (13.9 m) so
  neighbouring passes overlap. Overlap means a person on the edge of one pass
  gets a second chance to be seen.
- `split_sectors()`: the village is cut into N vertical strips, one per drone.
- `lawnmower()`: each strip is covered with back-and-forth passes. The
  number of lanes is rounded up, then the lanes are spread evenly. That
  rounding is why 5 drones get more overlap than 4 (see the results).
- `reassign()`: when a drone dies, its unflown lanes are "orphans". For each
  orphan, every surviving drone computes how long its whole job would take
  if it added that lane. The lane goes to whoever would still finish first.
  Repeat until no orphans are left. This spreads the extra work instead of
  giving it all to the nearest neighbour.

## 3. `drone_agent_one_drone_one_job.py`: one drone

A small state machine:

```
WAIT ─plan─► TAKEOFF ─15 m─► SEARCH ─no lanes left─► RETURN ─► LAND ─► DONE
                                ▲                       │
                                └──── extra lanes ──────┘
any state ── fail_at reached ──► DEAD (motors off, stops talking)
```

- `fly_to()` is a proportional controller: speed toward the target is
  `0.8 x distance`, capped at 5 m/s. Gazebo's controller wants velocity in
  the drone's own frame, so the world velocity is rotated by the drone's yaw.
- `report()` sends position, state and remaining lanes every 0.5 s. This is
  also the heartbeat. A dead drone sends nothing, and silence is how the
  ground station finds out.
- Failure is injected with the `fail_at` parameter. The drone disables its
  motors and falls. It does not announce its own death, because a real
  drone that loses power can't.

## 4. `detector_is_anyone_there.py`: finding people (simulated)

There is no camera image or neural network yet. The detector answers: "if a
real person detector were running, would it have spotted this person now?"

- Only people inside the camera footprint can be seen.
- Only between 10 and 20 m altitude.
- One pass over a person in the open: 95 % chance. Next to rubble: 60 %.
  These two numbers are **my assumptions**, not measurements. Replacing them
  with numbers from a real YOLOv8 model on aerial images is the next step.
- `per_tick()` converts "per pass" into "per 0.05 s step", so the result does
  not depend on how often the code runs.
- `CoverageMap` splits the ground into 2 m cells and marks a cell as searched
  once it has been inside a footprint.

## 5. `coordinator_the_boss.py`: the ground station

1. Reads the village, splits sectors, builds lanes.
2. Sends each drone its plan, repeating until the drone confirms (its
   status stops saying WAIT). Messages can be lost, so it doesn't send once
   and hope.
3. Watches heartbeats. 2 s of silence: the drone is declared lost, its
   remaining lanes go through `reassign()`, and the new lanes are sent as
   "append" messages.
4. Runs the detector on each drone's position. When someone is found it
   logs it and puts a green beacon on the map in Gazebo.
5. When every living drone has landed, it writes a results file and stops
   the whole launch.

## 6. `fastsim_4400_missions_later.py`: why there are two simulators

Gazebo runs in real time, so one mission takes 3-7 minutes. 2,200 missions
would take days. `fastsim_4400_missions_later.py` replays the same mission with point-mass
drones (same planner, same detector, same controller gains, same 2 s
heartbeat timeout), which takes a fraction of a second per mission.
`experiments/calibration.md` compares the two on the same villages.

## 7. Known limits of v0.1

- Flat ground. Real Al Haouz villages are on slopes, and terrain changes
  the camera footprint and the safe altitude.
- The detector is a probability, not a camera.
- Perfect communication: every message arrives. After an earthquake the
  network is often down.
- Sectors are equal strips. They ignore where people are likely to be.
  Searching collapsed areas first would find people sooner.
- No battery model and no wind.
- No PX4 yet: Gazebo's own velocity controller flies the drones.
