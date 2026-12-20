"""Calculate the physical examples and sweep uncertain propagation inputs."""
from dataclasses import replace
from itertools import product
from math import log10, pi, sqrt
from pathlib import Path

import numpy as np

from rail_model import (
    BASE, SHORT, C, F, SCENARIOS, POLICIES, choose_mask, fspl, mean_capacity,
    mean_rate_estimate, write_csv,
)


def normalized_ici(offset_hz):
    return 10 * np.log10(1 - np.sinc(offset_hz / 78_125)**2)


def two_path_waveform(output):
    # Co-moving Tx/Rx; example of a moving reflection point at 1.5 m/s.
    # Max radial excursion gives a 2v/lambda path derivative.
    # The direct relative tap power is -6 dB while blocked, unblocked elsewhere.
    t = np.linspace(0, 0.8, 1601)
    n = np.arange(-116, 117)
    subtone = n * 78_125
    reflect_delay = 50e-9
    car_speed = 300 / 3.6
    rows = []
    for f in F:
        f_person = 3.0 * f/C
        f_exterior = 2 * car_speed * f/C
        direct = np.where((0.25 <= t) & (t < 0.65), 10**(-6/20), 1.0)[:, None]
        reflected = 0.8 * np.exp(2j*pi*(f_person*t[:, None] - reflect_delay*subtone[None,:]))
        exterior = 0.1 * np.exp(2j*pi*(f_exterior*t[:, None] - 333e-9*subtone[None,:]))
        for name, response in (("internal_paths", direct + reflected),
                               ("with_external_echo", direct + reflected + exterior)):
            scaled = np.abs(response)**2
            db = 10*np.log10(np.maximum(scaled, 1e-12))
            rows.append((f/1e9, name, *np.quantile(db, [0.01, 0.1, 0.5]),
                         float(np.mean(db < -10)), float(10*np.log10(np.mean(scaled)))))
    write_csv(output / "waveform_example.csv",
              ("GHz","case","tone_p01_dB","tone_p10_dB","tone_median_dB",
               "fraction_time_tones_below_minus10dB","mean_linear_power_dB"), rows)


def sensitivity_sweep(output):
    scenario = SCENARIOS[1]
    rows = []
    for loss, extra, blocked, penalty, placement in product(
        (7, 15, 23, 30, 35), (-4, 0, 4), (.15, .30, .50), (-3, 0, 3), ("BASE","SHORT")
    ):
        s = replace(scenario, door_loss_24=(loss, 15), extra_door_loss_57=extra,
                    body_fraction_door=blocked, rx_penalty=(penalty, penalty))
        mean = mean_rate_estimate(s, BASE if placement == "BASE" else SHORT)
        single = max(mean_capacity(mean, POLICIES[k], 1)
                     for k in ("single_24", "single_57"))
        for k in (.45, .60, .85, 1.0):
            mask = choose_mask(mean, k)
            result = mean_capacity(mean, mask, k)
            fixed = mean_capacity(mean, POLICIES["alternate"], k)
            rows.append((loss, extra, blocked, penalty, placement, k, single, result, fixed,
                         result/single if single else 0, fixed/single if single else 0,
                         "".join(map(str, mask))))
    write_csv(output / "sensitivity.csv",
              ("door1_loss_24_dB","door_57_extra_dB","blocked_fraction","rx_threshold_shift_dB",
               "placement","concurrency","best_single_Mbit_s","best_calibrated_Mbit_s",
               "fixed_alternating_Mbit_s","calibrated_over_single","alternating_over_single","mask"),
              rows)


def main(output):
    output.mkdir(exist_ok=True, parents=True)
    rows = []
    for f in F:
        wavelength = C/f
        v = 300/3.6
        rows.append((f/1e9, wavelength, float(fspl(1,f)), 1.5/wavelength, 3/wavelength,
                     v/wavelength, 2*v/wavelength, 2*pi*.05/wavelength,
                     sqrt(wavelength*5), sqrt(wavelength*1.25),
                     normalized_ici(3/wavelength), normalized_ici(2*v/wavelength)))
    write_csv(output / "rf_geometry.csv", ("GHz","lambda_m","fspl_1m_dB","walker_direct_Hz",
              "walker_reflection_Hz","ground_station_Hz","ground_echo_Hz","jitter_Hz",
              "fresnel_20m_m","fresnel_5m_m","walker_ici_dBc","external_ici_dBc"), rows)

    noise = 10**(-94/10)
    isolation = []
    for wanted, target in ((-65,20),(-78,12)):
        max_i = 10*log10(10**((wanted-target)/10) - noise)
        sinrs = [wanted - 10*log10(noise + 10**((-68-loss)/10)) for loss in (0,7,23)]
        isolation.append((wanted,target,max_i,-68-max_i,*sinrs))
    write_csv(output / "isolation_check.csv", ("wanted_dBm","target_SINR_dB","max_unwanted_dBm",
              "required_isolation_dB","SINR_no_wall_dB","SINR_7dB_dB","SINR_23dB_dB"), isolation)
    two_path_waveform(output)
    sensitivity_sweep(output)


if __name__ == "__main__":
    main(Path(__file__).resolve().parent / "results")
