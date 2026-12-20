#!/usr/bin/env bash
set -euo pipefail
for prog in radio file chain online guard robust; do
    g++ -std=c++17 -O3 -Wall -Wextra "$prog.cpp" -o "$prog.run"
done
python3 -m unittest -v
python3 dp.py | tee dp.log
python3 batch_exact.py | tee batch_exact.log
python3 placement.py | tee placement.log
python3 cost.py | tee cost.log
python3 minimax.py | tee minimax.log
python3 horizon.py
./radio.run 1000 > radio.csv
python3 stats.py | tee stats.log
./file.run 1000 10 4000000 > file10.csv
./file.run 200 100 5000000 > file100.csv
python3 files_summary.py | tee files.log
./chain.run 300 > chain.csv
python3 chainstats.py | tee chain.log
./online.run 1000 > online.csv
python3 online_summary.py | tee online.log
./guard.run 500 > guard.csv
python3 guard_summary.py | tee guard.log
./robust.run 500 > double.csv
python3 double_summary.py | tee double.log
python3 extra.py
python3 latency.py | tee latency.log
g++ -std=c++17 -O3 -Wall -Wextra sweep.cpp -o sweep.run
./sweep.run > sweep.csv
python3 sweep_stats.py
