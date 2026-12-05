#!/bin/bash
# Runs the pyRobots demo + the upstream unittest suite; prints "[demo] RESULT: PASS|FAIL".
cd /tmp
status=0
echo "[demo] === 1/2 executive-control demo (docker/demo/demo.py) ==="
timeout 120 python /pyrobots/docker/demo/demo.py || status=1
echo "[demo] === 2/2 upstream unittests (testing/base.py) ==="
timeout 120 python /pyrobots/testing/base.py 2>&1 | tail -n 8
[ "${PIPESTATUS[0]}" -eq 0 ] || status=1
if [ $status -eq 0 ]; then echo "[demo] RESULT: PASS"; else echo "[demo] RESULT: FAIL"; exit 1; fi
