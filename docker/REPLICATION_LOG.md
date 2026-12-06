---
venue: IROS
year: 2015
repo: chili-epfl__pyrobots
url: https://github.com/chili-epfl/pyrobots
commit: d5dd3bd
paper: PYROBOTS, a toolset for robot executive control
languages: Python (2.7)
ros: none (optional ROS 1 support not exercised)
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, .dockerignore, docker/demo/run_demo.sh, docker/demo/demo.py, docker/shims/decorators.py, docker/shims/signals.py
base_image: python:2.7.18-slim-buster
gpu_required: "no"
data: none
demo: simulated mobile robot exercising pyRobots actions-as-futures, cancellation, resource locks, compound resources, events, sub-action cancellation and pose frames (8 checks) + upstream unittests
run_command: docker build --progress=plain -t osrr/chili-epfl__pyrobots:demo . && docker run --rm --name osrr_pyrobots osrr/chili-epfl__pyrobots:demo
result: success
result_detail: demo 8/8 checks passed (cancel in 0.06 s, lock serialisation, event-triggered emergency stop cancels patrol + sub-action, frame transforms exact); upstream unittests 3 passed; stable over 3 runs
fixes: pinned Python 2.7.18 + futures 3.3.0 + numpy 1.16.6 (code is py2-only); added shims robots.decorators / robots.signals that README and testing/base.py import but no longer exist; demo uses @action above @lock (README order silently disables locking); demo yields 0.1 s before cancel_all_others to avoid an upstream race
image_size: 225 MB
build_minutes: 1
work_minutes: 25
date: "2026-12-04"
---

## Summary

pyRobots is a small pure-Python library (no algorithms to benchmark, no data) providing executive-control primitives for robots: `@action` functions run as cancellable futures, `@lock` resource management, event monitors (`robot.whenever(...).do(...)`), and pose/frame management. It was replicated in a Python 2.7 Docker image. A headless demo drives a simulated mobile robot through every feature the paper describes, and the upstream unittest file is run too. Result: 8/8 demo checks and 3/3 unittests pass, every run.

## Repository

- `src/robots/` — `robot.py` (GenericRobot), `concurrency/` (action decorator, SignalingThread with `sys.settrace`-based cancellation, RobotAction futures, executor), `resources/` (Resource, CompoundResource, lock), `events/`, `poses/` (PoseManager, Gohlke transformations, optional ROS tf frames).
- `testing/base.py` (3 unittests), `testing/test_action_cancelling.py` (interactive, waits for Ctrl+C; not used).
- Deps: `futures`, `numpy`. No Dockerfile upstream. Last commit (2019) only made `setup.py` py3-parsable; the runtime code is still Python 2 (`import thread`, `basestring`, implicit relative imports, override of `_Thread__bootstrap`).

## Steps

1. Read README/source. Picked `python:2.7.18-slim-buster`; `pip install futures==3.3.0 numpy==1.16.6`; `python setup.py install`. Build took ~13 s.
2. `README.md` and `testing/base.py` import `robots.decorators` and `robots.signals`, which no longer exist in the tree. Added two re-export shims (`docker/shims/`) copied into the installed package by the Dockerfile (upstream files untouched).
3. Wrote `docker/demo/demo.py`. First run: 5/8. Locking checks failed (`2nd wave started -0.65s after 1st ended`, `busy -> 'scratched'`). Cause: I had followed the README's decorator order `@lock(X)` above `@action`; `lockawarefn` checks `_locked_res` on the *raw* function, so `@lock` must sit below `@action` (as `lock.py`'s docstring shows). With the README order, locking is silently a no-op. Fixed the demo's order.
4. Same run: `emergency_stop` (triggered by a bumper event) raised `UnboundLocalError: local variable 'myself' referenced before assignment` in `RobotActionExecutor.cancel_all_others`. Cause: an upstream race. `submit()` starts the thread before appending the future to `self.futures`, so an action that calls `cancel_all_others()` right away cannot find itself. Workaround in the demo: `robot.sleep(0.1)` before calling it.
5. Re-run: 8/8 checks and 3/3 unittests pass; repeated 3 times, stable.

## Result

```
[demo] CHECK action_is_future:            ok (call returned in 0.000s, result=1.00, odom x=1.00)
[demo] CHECK cancellation:                ok (cancelled after 0.20m, cancel took 0.064s, stop() called 1)
[demo] CHECK lock_serialises:             ok (2nd wave started 0.05s after 1st ended)
[demo] CHECK lock_nowait_skips:           ok (busy -> None, free -> 'scratched')
[demo] CHECK compound_resource:           ok (left_kick started 0.10s after move ended)
[demo] CHECK event_triggers_action:       ok (timeline: patrol start | move(10.0) start | emergency_stop fired | beep (battery low) | motors stopped | move(10.0) cancelled after 0.25m | patrol cancelled | motors stopped)
[demo] CHECK subaction_cancelled:         ok (patrol done=True)
[demo] CHECK poses_frames:                ok (map(1,0)->base_link=(-1.00,1.00), dist=1.4142, yaw=1.5708, pan=0.000 tilt=0.464)
[demo] 8/8 checks passed
[demo] === 2/2 upstream unittests (testing/base.py) ===
Ran 3 tests in 1.505s
OK
[demo] RESULT: PASS
```

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/chili-epfl__pyrobots.git
cd chili-epfl__pyrobots
docker build --progress=plain -t osrr/chili-epfl__pyrobots:demo .
docker run --rm --name osrr_pyrobots osrr/chili-epfl__pyrobots:demo
# upstream tests only:
docker run --rm osrr/chili-epfl__pyrobots:demo python /pyrobots/testing/base.py
```

## Limitations / notes

- The paper presents a software toolset, not an algorithm with quantitative results, so the replication checks that the described mechanisms behave as stated. It does not reproduce robot experiments. ROS (tf frames, rosout logging) and NAOqi integration were not tested because they need ROS 1 under Python 2 or robot SDKs.
- The library is Python 2 only, despite the last commit's "python3 compatible" setup.py.
- Upstream issues found: (a) the README decorator order `@lock` above `@action` disables locking; (b) a race in `cancel_all_others()` when it is called right after an action starts; (c) `robots.decorators` / `robots.signals` are referenced but missing; (d) closing event monitors prints an unhandled `ActionCancelled` traceback from the monitor thread (harmless, visible in the demo output); (e) a "No handlers could be found for logger robots.position.ros" warning at import.
- No GPU is used and there is no other code path that needs one.
