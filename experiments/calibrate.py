#!/usr/bin/env python3
"""Compare full Gazebo runs (results JSON from the coordinator) with the
fast simulator on the same village and the same failure.

usage: calibrate.py GAZEBO_RESULT.json [...]
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from maddi.fastsim_4400_missions_later import run  # noqa: E402

rows = ["| run | drones | failure | Gazebo: 90% / 99% / mission (s) | fast sim: 90% / 99% / mission (s) | difference at 99% |",
        "|---|---|---|---|---|---|"]
for path in sys.argv[1:]:
    r = json.load(open(path))
    log = r["log"]
    t90 = next((x[0] for x in log if x[1] >= 0.9), None)
    t99 = next((x[0] for x in log if x[1] >= 0.99), None)
    fail = None
    lost = [e for e in r["events"] if "LOST" in e[1]]
    if lost:
        i = int(re.search(r"drone_(\d+)", lost[0][1]).group(1))
        fail = (i, lost[0][0] - 2.0)          # lost is declared 2 s after the failure
    f = run(r["n_drones"], r["seed"], fail)
    diff = (t99 - f["t99"]) / t99 * 100
    rows.append(f"| {os.path.basename(path)} | {r['n_drones']} | "
                f"{'drone %d at %.0f s' % fail if fail else 'none'} | "
                f"{t90:.0f} / {t99:.0f} / {r['time_s']:.0f} | {f['t90']:.0f} / {f['t99']:.0f} / {f['t_mission']:.0f} | "
                f"{diff:+.1f}% |")
print("\n".join(rows))
