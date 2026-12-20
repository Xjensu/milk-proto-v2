"""Paired comparisons, timestep sensitivity and matched crowd stress test."""
import csv
from dataclasses import replace
from pathlib import Path

import numpy as np
import rail_model as m

OUT = Path(__file__).resolve().parent / "results"


def bootstrap():
    rows = list(csv.DictReader((OUT / "paired_trials.csv").open()))
    cases = (
        ("weak_first_door", "single_24", "calibrated"),
        ("busy_24", "single_57", "calibrated"),
        ("severe_doors", "single_24", "calibrated"),
    )
    out = []
    rng = np.random.default_rng(1829)
    for scenario, base_policy, new_policy in cases:
        info = {}
        for geometry, pol in (("BASE", base_policy), ("SHORT", new_policy)):
            values = {int(r["trial"]):float(r["completion_s"]) for r in rows
                      if r["scenario"] == scenario and r["geometry"] == geometry
                      and r["policy"] == pol and r["file_MB"] == "100"}
            info[geometry] = np.array([values[i] for i in range(len(values))])
        base, new = info["BASE"], info["SHORT"]
        indices = rng.integers(len(base), size=(3000, len(base)))
        ratios = np.median(base[indices], axis=1) / np.median(new[indices], axis=1)
        out.append((scenario, len(base), np.median(base) / np.median(new),
                    *np.quantile(ratios, (.025, .975))))
    m.write_csv(OUT / "paired_bootstrap.csv",
                ("scenario","trials","p50_ratio","bootstrap_low","bootstrap_high"), out)


def stress():
    out = []
    scenario = m.SCENARIOS[1]
    for common in (False, True):
        s = replace(scenario, shared_passengers=common)
        trace = m.random_traces(s, 120, 168763)
        for loc, anchors in (("BASE", m.BASE), ("SHORT", m.SHORT)):
            observed = m.estimate_rate_trace(s, anchors, trace)
            plan = m.choose_mask(m.mean_rate_estimate(s, anchors), s.concurrency)
            for label, mask in (("single_24", (0, 0, 0, 0)), ("calibrated", plan)):
                for substeps in (1, 2):
                    old = m.DT
                    try:
                        m.DT = old / substeps
                        done, fraction = m.simulate(np.repeat(observed, substeps, axis=0), mask, s.concurrency, 100)
                        out.append((common, loc, label, m.DT, *m.statistics(done, fraction)))
                    finally:
                        m.DT = old
    m.write_csv(OUT / "resolution_crowding.csv",
                ("both_vestibules_share_body_state","positions","policy","slot_s","completed_pct",
                 "p50_all_s","p95_all_s","mean_fraction","p50_completed_only_s"), out)


if __name__ == "__main__":
    bootstrap()
    stress()
