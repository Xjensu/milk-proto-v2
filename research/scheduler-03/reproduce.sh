#!/bin/bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
build(){
    sed -e "s/for(int mb:{10,100})/for(int mb:{$1})/" -e "s/7200000/$2/g" relay.cpp > "$tmp/x.cpp"
    g++ -O3 -Wall -Wextra -std=c++17 -I. "$tmp/x.cpp" -o "$tmp/sim"
    "$tmp/sim" "$3" > "$4.csv"
}
if [ "${1:-}" != extra ]; then
 build 10,100 7200000 300 runs
 build 1 8300000 2700 micro
 build 23 9300000 400 body
 build 5 9400000 540 five
 for p in analyze online guarded watch watch5 mixed; do python3 "$p.py"; done
 python3 transfer.py
fi
build 1 10300000 660 micro_new
build 5 10400000 528 five_new
sed -e 's/micro.csv/micro_new.csv/g;s/five.csv/five_new.csv/g;s/8300000/10300000/g;s/9400000/10400000/g;s/mixed.csv/hold.csv/g;s/mixed_summary.csv/hold_summary.csv/g' mixed.py > "$tmp/hold.py"
PYTHONPATH=. python3 "$tmp/hold.py"
python3 -m unittest -v
