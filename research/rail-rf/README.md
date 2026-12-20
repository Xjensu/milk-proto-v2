# Reproduce the MILK train radio analysis

Install dependencies with `python3 -m pip install -r requirements.txt`.
Run the following commands from this directory:

```sh
python3 rail_model.py --trials 240 --seed 824295 --output results
python3 physical_checks.py
python3 check_robustness.py
```

The main simulation checks a continuous 20 Mbit/s link, contention ratios,
complete failure of an intermediate link, and progress after temporary recovery.
It generates paired synthetic radio scenarios for both geometries and file sizes.
The follow-up scripts calculate Doppler, Fresnel clearance and the interference
budget and compare 100 ms/50 ms scheduler slots and correlated human blockage.

| Output | What it contains |
|---|---|
| `link_budget.csv` | Median unobstructed received power, mean useful rate and zero-rate time |
| `results.csv` | Four-hop results, completion share and percentiles |
| `shorter_paths.csv` | Two- and three-hop prefixes of the weak-vestibule scenario |
| `paired_trials.csv` | Individual trials and final fraction for four-hop cases |
| `sensitivity.csv` | 1,080 geometry, attenuation, concurrency and threshold combinations |
| `waveform_example.csv` | Illustrative channel-response percentiles over time and tones |
| `rf_geometry.csv`, `isolation_check.csv` | Link physics and co-channel interference examples |
| `paired_bootstrap.csv`, `resolution_crowding.csv` | Model sampling and solver sensitivity |
| `completion_ecdf.png`, `vestibule_loss.png` | Model plots |

`inf` is a censored completion time at 240 s. Bits and bytes use decimal
Mbps and MB. Block and buffer sizes use binary KiB and MiB. All RF inputs
and assumptions are documented in the accompanying research report. The data
are modeled and carry no field-performance claim.
