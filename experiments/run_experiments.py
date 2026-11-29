#!/usr/bin/env python3
"""Batch experiments with the fast simulator. Writes CSV files and charts
into experiments/results/.

E1  swarm size:    1-6 drones, no failure, 200 villages each
E2  one failure:   2-6 drones, one random drone dies at a random moment,
                   with takeover (re-planning) vs without
"""
import csv
import os
import random
import statistics as st
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from maddi.fastsim_4400_missions_later import run  # noqa: E402

# usage: run_experiments.py [village|campus]
SCEN = sys.argv[1] if len(sys.argv) > 1 else "village"
NSURV = 20 if SCEN == "campus" else 12
PLACE = "campus" if SCEN == "campus" else "village"
OUT = os.path.join(os.path.dirname(__file__), "results" if SCEN == "village" else f"results_{SCEN}")
SEEDS = range(1, 201)


def sim(n, seed, fail=None, takeover=True):
    return run(n, seed, fail, takeover, survivors=NSURV, scenario=SCEN)


def e1_job(args):
    n, seed = args
    return sim(n, seed)


def e2_job(args):
    n, seed = args
    rng = random.Random(seed * 31 + n)
    base = sim(n, seed)
    who = rng.randrange(n)
    when = rng.uniform(0.2, 0.8) * base["t99"]
    a = sim(n, seed, (who, when), takeover=True)
    b = sim(n, seed, (who, when), takeover=False)
    return base, a, b, who, round(when, 1)


def mean_ci(xs):
    """mean and 95 % confidence half-width (normal approximation)"""
    xs = [x for x in xs if x is not None]
    m = st.mean(xs)
    h = 1.96 * st.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else 0.0
    return m, h


def main():
    os.makedirs(OUT, exist_ok=True)
    with Pool() as pool:
        e1 = pool.map(e1_job, [(n, s) for n in range(1, 7) for s in SEEDS])
        e2 = pool.map(e2_job, [(n, s) for n in range(2, 7) for s in SEEDS])

    with open(os.path.join(OUT, "e1_swarm_size.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(e1[0].keys()))
        w.writeheader()
        w.writerows(e1)
    with open(os.path.join(OUT, "e2_failure.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "seed", "failed_drone", "fail_time", "t99_nofail",
                    "t_mission_nofail", "found_nofail",
                    "cov_takeover", "t_mission_takeover", "found_takeover",
                    "cov_none", "found_none"])
        for base, a, b, who, when in e2:
            w.writerow([base["n"], base["seed"], who, when, base["t99"], base["t_mission"],
                        base["found"], a["coverage"], a["t_mission"], a["found"],
                        b["coverage"], b["found"]])

    # ---- summary table ----
    lines = [f"# Results, {PLACE} (fast simulator, 200 random scenarios per setting)", "",
             "## E1: swarm size, no failure", "",
             "| drones | time to 99% coverage (s) | full mission incl. return (s) | survivors found | first find (s) |",
             "|---|---|---|---|---|"]
    e1_sum = {}
    for n in range(1, 7):
        rs = [r for r in e1 if r["n"] == n]
        t99 = mean_ci([r["t99"] for r in rs])
        tm = mean_ci([r["t_mission"] for r in rs])
        fd = mean_ci([r["found"] / r["survivors"] for r in rs])
        tf = mean_ci([r["t_first"] for r in rs])
        e1_sum[n] = (t99, tm, fd)
        lines.append(f"| {n} | {t99[0]:.0f} ± {t99[1]:.0f} | {tm[0]:.0f} ± {tm[1]:.0f} | "
                     f"{fd[0]:.1%} ± {fd[1]:.1%} | {tf[0]:.0f} ± {tf[1]:.0f} |")
    rub = sum(r["rubble_found"] for r in e1) / sum(r["rubble_total"] for r in e1)
    opn = (sum(r["found"] - r["rubble_found"] for r in e1) /
           sum(r["survivors"] - r["rubble_total"] for r in e1))
    lines += ["", f"Detection rate over all E1 runs: in the open {opn:.1%}, next to rubble {rub:.1%}.", "",
              "## E2: one drone fails mid-mission", "",
              "| drones | coverage, no re-planning | coverage, with takeover | survivors found: none / takeover / no failure | extra mission time from takeover (s) |",
              "|---|---|---|---|---|"]
    for n in range(2, 7):
        rs = [x for x in e2 if x[0]["n"] == n]
        cn = mean_ci([b["coverage"] for _, _, b, _, _ in rs])
        ct = mean_ci([a["coverage"] for _, a, _, _, _ in rs])
        fn = mean_ci([b["found"] / b["survivors"] for _, _, b, _, _ in rs])
        ft = mean_ci([a["found"] / a["survivors"] for _, a, _, _, _ in rs])
        f0 = mean_ci([x["found"] / x["survivors"] for x, _, _, _, _ in rs])
        dt = mean_ci([a["t_mission"] - x["t_mission"] for x, a, _, _, _ in rs])
        lines.append(f"| {n} | {cn[0]:.1%} ± {cn[1]:.1%} | {ct[0]:.1%} ± {ct[1]:.1%} | "
                     f"{fn[0]:.1%} / {ft[0]:.1%} / {f0[0]:.1%} | +{dt[0]:.0f} ± {dt[1]:.0f} |")
    lines += ["", "± is a 95% confidence interval of the mean."]
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    charts(e1, e2)


def charts(e1, e2):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    ns = list(range(1, 7))

    # chart 1: search time vs swarm size, with ideal 1/n line
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    m = [mean_ci([r["t99"] for r in e1 if r["n"] == n]) for n in ns]
    ax.errorbar(ns, [x[0] / 60 for x in m], yerr=[x[1] / 60 for x in m], fmt="o-",
                color="#d9480f", capsize=4, label="simulated")
    ax.plot(ns, [m[0][0] / 60 / n for n in ns], "--", color="#868e96", label="ideal (1 / n)")
    ax.set_xlabel("number of drones")
    ax.set_ylabel(f"time to search 99% of the {PLACE} (min)")
    ax.set_xticks(ns)
    ax.legend(frameon=False)
    ax.set_title("More drones, faster search, but not perfectly", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig1_search_time.png"), dpi=200)

    # chart 2: coverage after a failure, with and without takeover
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    n2 = list(range(2, 7))
    none = [mean_ci([b["coverage"] for x, a, b, _, _ in e2 if x["n"] == n])[0] * 100 for n in n2]
    take = [mean_ci([a["coverage"] for x, a, b, _, _ in e2 if x["n"] == n])[0] * 100 for n in n2]
    w = 0.38
    ax.bar([n - w / 2 for n in n2], none, w, color="#adb5bd", label="drone lost, no re-planning")
    ax.bar([n + w / 2 for n in n2], take, w, color="#d9480f", label="drone lost, others take over")
    ax.set_ylim(50, 115)
    ax.set_yticks(range(50, 101, 10))
    ax.set_xlabel("number of drones")
    ax.set_ylabel(f"{PLACE} covered (%)")
    ax.set_xticks(n2)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=9)
    ax.set_title("Losing one drone: what is left unsearched", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig2_failure_coverage.png"), dpi=200)

    # chart 3: share of survivors found as time goes on (average over villages)
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    tmax = max(r["t99"] for r in e1 if r["n"] == 1) * 1.05
    grid = [tmax * k / 100 for k in range(0, 101)]
    for n, c in zip((1, 3, 5), ("#868e96", "#1c7ed6", "#d9480f")):
        rs = [r for r in e1 if r["n"] == n]
        curve = [sum(sum(1 for x in r["find_times"] if x <= g) / r["survivors"] for r in rs) / len(rs)
                 for g in grid]
        ax.plot([g / 60 for g in grid], [100 * v for v in curve], color=c, lw=2,
                label=f"{n} drone{'s' if n > 1 else ''}")
    ax.set_xlim(0, tmax / 60)
    ax.set_xlabel("time since take-off (min)")
    ax.set_ylabel("survivors located (%)")
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("How fast survivors are located", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig3_survivors_over_time.png"), dpi=200)


if __name__ == "__main__":
    main()
