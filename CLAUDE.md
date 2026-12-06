# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

pyRobots (v2.2, IROS 2015 "PYROBOTS, a toolset for robot executive control") is a pure-Python **2.7** library for writing robot executive controllers. It turns plain functions into cancellable background *actions* (futures, one thread each), adds resource locking, event monitoring on the robot state, and pose/frame utilities. Middleware support (ROS 1 via rospy/tf) is optional (`supports=ROS`). No robot-specific code: you subclass `GenericRobot`.

The code is Python 2 only at runtime (`import thread`, `basestring`, implicit relative `import transformations`, and `SignalingThread` overrides the name-mangled `_Thread__bootstrap` to install a `sys.settrace` hook). Only `setup.py` was made py3-parsable in the last commit.

## Architecture (`src/robots/`)

- `robot.py` — `GenericRobot(actions=[...], supports=0, dummy=False, immediate=False)`: `state` (dict with attribute access), `executor`, `poses`, `events`; `on/whenever/wait`, `cancel_all`, `cancel_all_others`, `sleep` (active sleep so cancellation can interrupt), `load_actions` binds each `@action` function as `robot.<name>(...)`.
- `concurrency/action.py` — `@action` decorator: wraps the function, acquires `_locked_res` resources inside the action thread, submits to the executor, returns a `RobotAction` future (`wait()`, `result()`, `cancel()`).
- `concurrency/concurrency.py` — `SignalingThread` (raises `ActionCancelled`/`ActionPaused` from a trace function), `RobotAction(Future)` (tracks sub-actions; cancelling a parent cancels children), `RobotActionExecutor` (one thread per action, no pool).
- `resources/` — `Resource`, `CompoundResource`, `@lock(res, wait=True)`. **`@lock` must be placed below `@action`** (it tags the raw function; the README shows the opposite order, which silently disables locking).
- `events/events.py` — `EventMonitor` with conditions `value/becomes/above/below/increase/decrease` or a predicate; `.do(action)` starts a monitor thread; `blocking=True` waits for the triggered action.
- `poses/` — `PoseManager` (normalises list/dict poses, `inframe`, `distance`, `euler`, `pantilt`, `angular_distance`) with pluggable `FrameProvider`s; `ros_positions.ROSFrames` uses tf. `transformations.py` is Gohlke's library.
- `README.md` and `testing/base.py` import `robots.decorators` / `robots.signals`, which no longer exist (now `robots.concurrency` / `robots.resources`); the Docker image adds shims for them.

## Build / test

```bash
pip install futures numpy && python setup.py install      # Python 2.7
python testing/base.py                                     # 3 unittests (needs robots.decorators shim)
```

## Docker (replication)

- `Dockerfile` (python:2.7.18-slim-buster, futures 3.3.0, numpy 1.16.6) installs the package and copies `docker/shims/{decorators,signals}.py` into the installed `robots` package.
- Default command `docker/demo/run_demo.sh`: runs `docker/demo/demo.py` (simulated mobile robot, 8 checks: futures, cancellation, resource locks, wait=False skip, compound resources, events triggering actions, sub-action cancellation, pose frames) and the upstream unittests; prints `[demo] RESULT: PASS|FAIL`.

```bash
docker build --progress=plain -t osrr/chili-epfl__pyrobots:demo .
docker run --rm --name osrr_pyrobots osrr/chili-epfl__pyrobots:demo
```

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/chili-epfl__pyrobots:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/chili-epfl__pyrobots:demo osrr/chili-epfl__pyrobots:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
