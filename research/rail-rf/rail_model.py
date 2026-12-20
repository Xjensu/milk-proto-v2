"""Reproducible scenario model for an onboard MMP Wi-Fi chain.

Uses NumPy and Matplotlib. Synthetic time series, not train measurements.
Run: python3 rail_model.py --output results
"""
import argparse
import csv
from dataclasses import dataclass
from itertools import product
from math import log10, pi, sqrt
from pathlib import Path

import numpy as np

C = 299_792_458
F = np.array([2.4e9, 5.7e9])
PHY = np.array([0, 8.6, 17.2, 25.8, 34.4, 51.6, 68.8, 77.4, 86, 103.2, 114.7, 129, 143.4])
SENSITIVITY = np.array([
    [-93, -90, -88, -85, -81, -77, -76, -75, -70, -68, -65, -63],
    [-93, -92, -88, -85, -81, -77, -76, -75, -70, -68, -65, -60],
])
CHUNK = 256 * 1024 * 8  # bits
ETA = 0.60
EIRP = 16.0
LOSS_MISC = 8.0
MCS_MARGIN = 3.0
DT = 0.10
HORIZON = 240
BASE = (4, 14, 34, 54, 61)
SHORT = (4, 19, 24, 54, 61)
POLICIES = {
    "single_24": (0, 0, 0, 0),
    "single_57": (1, 1, 1, 1),
    "alternate": (1, 0, 1, 0),
    "by_role": (1, 0, 0, 1),
}


@dataclass(frozen=True)
class Scenario:
    name: str
    door_loss_24: tuple
    extra_door_loss_57: float
    body_fraction_door: float
    band_availability: tuple = (0.85, 0.85)
    rx_penalty: tuple = (0.0, 0.0)
    concurrency: float = 0.85
    shared_passengers: bool = False

    def loss(self):
        first, second = self.door_loss_24
        extra = self.extra_door_loss_57
        return np.array([[0, 0], [first, first + extra], [second, second + extra], [0, 0]])


SCENARIOS = (
    Scenario("light_obstruction", (12, 7), -3, 0.15),
    Scenario("weak_first_door", (23, 15), 0, 0.30),
    Scenario("busy_24", (23, 15), 0, 0.30, (0.48, 0.85), (4.0, 0.0)),
    Scenario("severe_doors", (32, 29), 2, 0.45),
    Scenario("rx_tx_self_interference", (23, 15), 0, 0.30, concurrency=0.45),
)


def fspl(distance, frequency):
    return 20 * np.log10(4 * np.pi * distance * frequency / C)


def receive_power(scenario, anchors):
    distance = np.diff(anchors)[:, None]
    exponent = np.array([1.0, 1.2, 1.2, 1.0])[:, None]
    return EIRP - fspl(1.0, F) - 10 * exponent * np.log10(distance) - LOSS_MISC - scenario.loss()


def mcs_rates(power, scenario):
    threshold = SENSITIVITY + MCS_MARGIN + np.array(scenario.rx_penalty)[:, None]
    passed = np.count_nonzero(power[..., None] >= threshold, axis=-1)
    return PHY[passed] * ETA * np.array(scenario.band_availability)


def mean_rate_estimate(scenario, anchors):
    # A fixed quantile integration, independent of the test traces.
    from statistics import NormalDist
    points = (np.arange(81) + 0.5) / 81
    z = np.array([NormalDist().inv_cdf(p) for p in points])
    sigma = np.array([2, 2.7, 2.7, 2])[None, :, None]
    margin = receive_power(scenario, anchors) + z[:, None, None] * sigma
    p = np.array([0.20, scenario.body_fraction_door, scenario.body_fraction_door, 0.20])[:, None]
    loss = np.array([8, 10, 10, 8])[:, None]
    return (1-p) * mcs_rates(margin, scenario).mean(0) + p * mcs_rates(margin-loss, scenario).mean(0)


def schedule_time_cost(groups, concurrency):
    # Ideal time/bit for two conflict domains, with symmetric concurrent penalty.
    if len(groups) == 1:
        return groups[0]
    smaller, larger = sorted(groups)
    if concurrency <= 0.5:
        return smaller + larger
    return larger + smaller * (1 / concurrency - 1)


def mean_capacity(rate, mask, concurrency):
    selected = rate[np.arange(len(mask)), mask]
    if np.any(selected <= 0):
        return 0.0
    groups = [sum(1 / selected[i] for i in range(len(mask)) if mask[i] == b) for b in sorted(set(mask))]
    return 1 / schedule_time_cost(groups, concurrency)


def choose_mask(rate, concurrency):
    masks = product((0, 1), repeat=len(rate))
    return max(masks, key=lambda mask: mean_capacity(rate, mask, concurrency))


def random_traces(scenario, num, seed):
    # Stationary two-state body shadow. Both bands share the same blocker.
    rng = np.random.default_rng(seed)
    steps = round(HORIZON / DT)
    p = np.array([0.20, scenario.body_fraction_door, scenario.body_fraction_door, 0.20])
    mean_block = np.array([0.65, 0.8, 0.8, 0.65])
    jump = -np.expm1(-DT / ((1-p) * mean_block))
    def body_rng():
        samples = rng.random((num, 4))
        if scenario.shared_passengers:
            samples[:, 2] = samples[:, 1]
        return samples

    body = body_rng() < p
    shadow = rng.normal(size=(num, 4, 3))
    rho = np.exp(-DT / 0.65)
    body_trace = np.empty((steps, num, 4), dtype=bool)
    shadow_trace = np.empty((steps, num, 4, 2), dtype=np.float32)
    for step in range(steps):
        body_trace[step] = body
        # Cross-band correlation 0.70 before the shared body attenuation.
        shadow_trace[step] = sqrt(0.70) * shadow[:, :, :1] + sqrt(0.30) * shadow[:, :, 1:]
        rnd = body_rng()
        body = np.where(body, rnd >= (1-p) * jump, rnd < p * jump)
        shadow = rho * shadow + sqrt(1-rho*rho) * rng.normal(size=(num, 4, 3))
    return body_trace, shadow_trace


def estimate_rate_trace(scenario, anchors, trace):
    body, shadow = trace
    sigma = np.array([2, 2.7, 2.7, 2])[:, None]
    blocked_loss = np.array([8, 10, 10, 8])[:, None]
    power = receive_power(scenario, anchors) + shadow * sigma - body[..., None] * blocked_loss
    return mcs_rates(power, scenario).astype(np.float32)


def committed(progress, total):
    chunks = np.floor((progress + 1e-5) / CHUNK) * CHUNK
    return np.where(progress + 1e-5 >= total, total, chunks)


def simulate(rates, mask, concurrency, file_mb):
    """Slot scheduler with full-block pipeline and lagged rate observations.

    A domain uses at most one link per slot. A link may retain partial receive
    state, but the next hop can consume only full verified blocks. A PHY outage
    stalls a transfer; session teardown / authentication delay are excluded.
    Two domains use disjoint physical radios at shared nodes if they operate
    concurrently. No MAC trace or external traffic beyond availability factors.
    """
    n = rates.shape[1]
    total = file_mb * 8e6
    hops = len(mask)
    received = np.zeros((n, hops))
    done = np.full(n, np.inf)
    buffer = 8 * 1024 * 1024 * 8
    index = np.arange(n)
    isolated = rates[:, :, np.arange(hops), mask]
    known = isolated[0].astype(float)
    retention = 0.65 ** (DT / 0.1)
    for step, actual in enumerate(isolated):
        active = np.isinf(done)
        if not np.any(active):
            break
        eligible_bits = committed(received, total)
        offered = np.column_stack((np.full(n, total), eligible_bits[:, :-1])) - received
        stored = received[:, :-1] - committed(received[:, 1:], total)
        target_space = np.column_stack((buffer - stored, np.full(n, total)))
        ready = np.minimum(offered, np.maximum(target_space, 0))
        queue = np.column_stack((np.minimum(offered[:, 0], buffer), stored))
        next_queue = np.column_stack((stored, np.zeros(n)))
        priority = (np.maximum(queue - next_queue, 0) + CHUNK) * known
        priority[(ready < 1e-5) | ~active[:, None] | (known <= 1e-9)] = -1
        picks, available = [], []
        for band in sorted(set(mask)):
            indices = np.flatnonzero(np.array(mask) == band)
            winner = indices[np.argmax(priority[:, indices], axis=1)]
            picks.append(winner)
            available.append(priority[index, winner] >= 0)

        if len(picks) == 2:
            simultaneous = available[0] & available[1]
            if concurrency <= 0.5:
                first = priority[index, picks[0]] >= priority[index, picks[1]]
                available[0] &= ~simultaneous | first
                available[1] &= ~simultaneous | ~first
                penalty = np.ones(n)
            else:
                penalty = np.where(simultaneous, concurrency, 1.0)
        else:
            penalty = np.ones(n)

        for winner, use_slot in zip(picks, available):
            capacity = actual[index, winner] * (DT * 1e6) * penalty
            moved = np.minimum(ready[index, winner], capacity)
            received[index, winner] += np.where(use_slot, moved, 0)

        complete = active & (received[:, -1] + 1e-5 >= total)
        done[complete] = (step+1)*DT
        known = retention * known + (1 - retention) * actual
    return done, received[:, -1] / total


def statistics(done, fraction):
    complete = done[np.isfinite(done)]
    def attained(p):
        rank = int(np.ceil(p * len(done)))
        return np.sort(done)[rank-1]
    return (
        100 * len(complete) / len(done), attained(0.50), attained(0.95),
        float(np.mean(fraction)), float(np.median(complete)) if len(complete) else float("inf"),
    )


def write_csv(path, headings, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(headings)
        writer.writerows(rows)


def model_checks():
    assert abs(fspl(1.0, 2.4e9) - 40.05) < 0.02
    assert np.isclose(schedule_time_cost([0.1, 0.1], 1.0), 0.1)
    assert np.isclose(schedule_time_cost([0.1, 0.1], 0.5), 0.2)
    ideal = np.full((800, 2, 4, 2), 20, dtype=np.float32)
    first, _ = simulate(ideal, (0, 0, 0, 0), 1, 10)
    second, _ = simulate(ideal, (1, 0, 1, 0), 1, 10)
    assert np.all((16 <= first) & (first < 18)), first
    assert np.all((8 <= second) & (second < 10)), second
    two, _ = simulate(ideal, (1, 0), 1, 10)
    assert np.all((4 <= two) & (two < 5)), two
    outage = ideal.copy()
    outage[:, :, 1, :] = 0
    none, carried = simulate(outage, (1, 0, 1, 0), 1, 10)
    assert np.all(np.isinf(none)) and np.all(carried == 0)
    retry = ideal.copy()
    retry[10:95, :, 1, :] = 0
    later, carried = simulate(retry, (1, 0, 1, 0), 1, 10)
    assert np.all(later > second) and np.all(carried > 0.999999)


def make_plots(output, detail):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(8.8, 4.8), layout="constrained")
    scenario = SCENARIOS[1]
    losses = np.arange(0, 38, 0.1)
    for anchors, linestyle in ((BASE, "-"), (SHORT, "--")):
        base = receive_power(scenario, anchors)[1] + scenario.loss()[1]
        for band, color, label in ((0, "#176a87", "2.4 GHz"), (1, "#b34937", "5.7 GHz")):
            watts = base[band] - losses - 10
            power = np.broadcast_to(watts[:, None], (len(losses), 2))
            rate = mcs_rates(power, scenario)[:, band]
            ax.step(losses, rate, where="post", color=color, linestyle=linestyle,
                    label=f"{label}, {int(np.diff(anchors)[1])} m")
    ax.axvline(23, color="#777777", linestyle=":", label="23 dB reference vestibule")
    ax.set(xlabel="Additional vestibule loss (dB)", ylabel="Modeled useful rate (Mbit/s)",
           title="First inter-car link with a passenger blocking the path")
    ax.grid(alpha=.24)
    ax.legend(ncol=2)
    fig.savefig(output / "vestibule_loss.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.8, 4.8), layout="constrained")
    for key, label, color in (
        (("BASE", "single_24"), "One 2.4 GHz domain", "#494e56"),
        (("BASE", "alternate"), "Fixed alternating bands", "#b34937"),
        (("BASE", "by_role"), "5.7 GHz access, 2.4 GHz inter-car", "#176a87"),
        (("SHORT", "calibrated"), "Shorten weak link + calibrated bands", "#2a8055"),
    ):
        done = detail[key]
        finite = np.sort(done[np.isfinite(done)])
        ax.step(np.r_[0, finite, HORIZON], np.r_[0, np.arange(1, len(finite)+1)/len(done), len(finite)/len(done)],
                where="post", label=label, color=color)
    ax.set(xlabel="Time since transfer begins (s)", ylabel="Fraction of 100 MB files delivered",
           title="Synthetic passenger motion, weak first vestibule", xlim=(0, 120), ylim=(0, 1.03))
    ax.grid(alpha=.24)
    ax.legend(loc="lower right")
    fig.savefig(output / "completion_ecdf.png", dpi=160)
    plt.close(fig)


def run(output, trials, seed):
    output.mkdir(exist_ok=True, parents=True)
    model_checks()
    budgets = []
    results = []
    individual = []
    plot_data = {}
    shorter_results = []
    for scenario in SCENARIOS:
        base_traces = random_traces(scenario, trials, seed)
        for name, anchors in (("BASE", BASE), ("SHORT", SHORT)):
            rates = estimate_rate_trace(scenario, anchors, base_traces)
            power = receive_power(scenario, anchors)
            mean_rates = rates.mean(axis=(0, 1))
            blockage = (rates <= 0).mean(axis=(0, 1))
            estimate = mean_rate_estimate(scenario, anchors)
            policies = dict(POLICIES, calibrated=choose_mask(estimate, scenario.concurrency))
            for i, d in enumerate(np.diff(anchors)):
                for band, f in enumerate(F):
                    budgets.append((scenario.name, name, i+1, d, f/1e9, power[i, band],
                                    mean_rates[i, band], blockage[i, band], estimate[i, band]))
            for policy, mask in policies.items():
                perf = mean_capacity(estimate, mask, scenario.concurrency)
                for size in (10, 100):
                    done, fraction = simulate(rates, mask, scenario.concurrency, size)
                    results.append((scenario.name, name, policy, "".join(str(x) for x in mask), size,
                                    scenario.concurrency, perf, *statistics(done, fraction)))
                    for j in range(trials):
                        individual.append((scenario.name, name, policy, size, j, done[j], fraction[j]))
                    if scenario.name == "weak_first_door" and size == 100:
                        plot_data[(name, policy)] = done
            if scenario.name == "weak_first_door":
                for hops in (2, 3):
                    shorter = {label: mask[:hops] for label, mask in POLICIES.items()}
                    shorter["calibrated"] = choose_mask(estimate[:hops], scenario.concurrency)
                    for label, mask in shorter.items():
                        perf = mean_capacity(estimate[:hops], mask, scenario.concurrency)
                        for size in (10, 100):
                            done, fraction = simulate(rates, mask, scenario.concurrency, size)
                            shorter_results.append((name, hops, label, "".join(str(x) for x in mask),
                                                    size, perf, *statistics(done, fraction)))
        print(f"{scenario.name}: done", flush=True)
    write_csv(output / "link_budget.csv",
              ("scenario","geometry","hop","distance_m","GHz","median_clear_rx_dBm","mean_Mbit_s",
               "zero_rate_fraction","calibration_mean_Mbit_s"), budgets)
    write_csv(output / "results.csv",
              ("scenario","geometry","policy","bands_0low_1high","file_MB","concurrent_rate_ratio",
               "nominal_estimate_Mbit_s","completed_pct","p50_all_s","p95_all_s","mean_fraction",
               "p50_completed_only_s"), results)
    write_csv(output / "paired_trials.csv",
              ("scenario","geometry","policy","file_MB","trial","completion_s","delivered_fraction"), individual)
    write_csv(output / "shorter_paths.csv",
              ("geometry","hops","policy","bands_0low_1high","file_MB","nominal_estimate_Mbit_s",
               "completed_pct","p50_all_s","p95_all_s","mean_fraction","p50_completed_only_s"),
              shorter_results)
    make_plots(output, plot_data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--trials", type=int, default=160)
    parser.add_argument("--seed", type=int, default=824295)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    run(args.output, args.trials, args.seed)
