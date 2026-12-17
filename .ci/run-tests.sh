#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -m compileall -q decisionproof tests
python3 -m unittest discover -s tests -v
python3 -m decisionproof live-evaluate >/dev/null
python3 -m decisionproof simulate >/dev/null
