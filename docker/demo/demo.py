#!/usr/bin/env python
# coding=utf-8
"""Headless demo of the pyRobots executive-control features described in the IROS 2015 paper.

A simulated mobile robot (pure Python, no middleware) exercises:
  1. @action  -> non-blocking actions returned as futures
  2. cancellation -> ActionCancelled raised inside the action thread, cleanup runs
  3. @lock(Resource) -> mutually exclusive actions are serialised
     (NB: @lock must be placed *below* @action, as in lock.py's docstring; the README's
     order @lock/@action silently disables locking)
  4. @lock(res, wait=False) -> action skipped when the resource is busy
  5. CompoundResource (WHEELS = LEFT + RIGHT) blocks actions locking a sub-resource
  6. sub-actions -> cancelling a parent cancels its running child
  7. events -> robot.whenever(state, value=..).do(action), robot.on(..., above=..)
  8. poses -> PoseManager frame conversions with a custom FrameProvider
Each check prints "[demo] CHECK <name>: ok|FAIL"; the script exits non-zero on failure.
"""
from __future__ import print_function
import math, sys, threading, time, logging

import robots
from robots import GenericRobot
from robots.concurrency import action, ActionCancelled
from robots.resources import Resource, CompoundResource, lock
from robots.poses import FrameProvider, UnknownFrameError

LEFTWHEEL = Resource("leftwheel")
RIGHTWHEEL = Resource("rightwheel")
WHEELS = CompoundResource(LEFTWHEEL, RIGHTWHEEL, name="wheels")
ARM = Resource("arm")

LOG = []  # (time, event) shared timeline
T0 = time.time()
_loglock = threading.Lock()
def mark(evt):
    with _loglock:
        LOG.append((time.time() - T0, evt))

class SimFrames(FrameProvider):
    """Frame provider backed by the simulated robot odometry (frame -> pose in 'map')."""
    def __init__(self, robot):
        self.robot = robot
    def get_transform(self, frame):
        frame = frame.lstrip("/")
        if frame == "base_link":
            x, y, th = self.robot.state.odom
            qx, qy, qz, qw = robots.poses.PoseManager.quaternion_from_euler(0, 0, th)
            return {"x": x, "y": y, "z": 0., "qx": qx, "qy": qy, "qz": qz, "qw": qw, "frame": "map"}
        if frame == "camera":  # 0.2m forward, 1.0m up on the robot, but expressed in map: compose
            base = self.robot.poses.get("base_link")
            p = self.robot.poses.inframe({"x": 0.2, "y": 0., "z": 1.0, "frame": "base_link"}, "map")
            p["qx"], p["qy"], p["qz"], p["qw"] = base["qx"], base["qy"], base["qz"], base["qw"]
            return p
        raise UnknownFrameError(frame)

class SimRobot(GenericRobot):
    def __init__(self):
        super(SimRobot, self).__init__(actions=[move, turn, wave, scratch_head, left_kick,
                                                 patrol, emergency_stop, beep])
        self.state.odom = (0., 0., 0.)   # x, y, theta in map
        self.state.bumper = False
        self.state.battery = 100.
        self.poses.add_frame_provider(SimFrames(self))
        self.stopped = 0
    def stop(self):
        self.stopped += 1
        mark("motors stopped")

@action
@lock(WHEELS)
def move(robot, dist, speed=1.0):
    """Drive straight `dist` metres along the heading, integrating odometry at 20 Hz."""
    mark("move(%s) start" % dist)
    try:
        travelled = 0.
        while travelled < dist:
            step = min(speed * 0.05, dist - travelled)
            x, y, th = robot.state.odom
            robot.state.odom = (x + step * math.cos(th), y + step * math.sin(th), th)
            travelled += step
            robot.sleep(0.05)
        mark("move(%s) done" % dist)
        return travelled
    except ActionCancelled:
        robot.stop()
        mark("move(%s) cancelled after %.2fm" % (dist, travelled))
        return -travelled

@action
@lock(WHEELS)
def turn(robot, angle):
    mark("turn start")
    x, y, th = robot.state.odom
    robot.sleep(0.2)
    robot.state.odom = (x, y, th + angle)
    mark("turn done")

@action
@lock(ARM)
def wave(robot):
    mark("wave start")
    robot.sleep(0.6)
    mark("wave done")
    return "waved"

@action
@lock(ARM, wait=False)
def scratch_head(robot):
    mark("scratch_head run")
    return "scratched"

@action
@lock(LEFTWHEEL)
def left_kick(robot):
    mark("left_kick start")
    robot.sleep(0.1)
    mark("left_kick done")

@action
def patrol(robot):
    """Parent action: an endless square patrol made of move/turn sub-actions."""
    mark("patrol start")
    try:
        while True:
            robot.move(10.).wait()
            robot.turn(math.pi / 2).wait()
    except ActionCancelled:
        mark("patrol cancelled")

@action
def emergency_stop(robot):
    mark("emergency_stop fired")
    # Upstream race: RobotActionExecutor.submit() starts the thread *before* appending the
    # future to its list, so cancel_all_others() called immediately from a fresh action
    # cannot find "itself" (UnboundLocalError 'myself'). Yield one tick first.
    robot.sleep(0.1)
    robot.cancel_all_others()
    robot.stop()

@action
def beep(robot):
    mark("beep (battery low)")

RESULTS = []
def check(name, cond, info=""):
    RESULTS.append(bool(cond))
    print("[demo] CHECK %-28s %s %s" % (name + ":", "ok" if cond else "FAIL", info))
    sys.stdout.flush()

def t_of(evt):
    for t, e in LOG:
        if e == evt:
            return t
    return None

def main():
    logging.getLogger("robots").setLevel(logging.WARNING)
    with SimRobot() as robot:
        robot.silent()
        print("[demo] pyRobots %s, actions: %s" % (robots.__version__,
              ", ".join(a.__name__ for a in robot._available_actions([move, turn, wave, scratch_head, left_kick, patrol, emergency_stop, beep]))))

        # 1. actions are futures (non-blocking)
        t = time.time()
        fut = robot.move(1.0)
        dt_call = time.time() - t
        res = fut.wait()
        x, y, th = robot.state.odom
        check("action_is_future", dt_call < 0.1 and abs(res - 1.0) < 1e-6 and abs(x - 1.0) < 1e-6,
              "(call returned in %.3fs, result=%.2f, odom x=%.2f)" % (dt_call, res, x))

        # 2. cancellation
        fut = robot.move(50.0)
        time.sleep(0.5)
        t = time.time()
        fut.cancel()
        dt_cancel = time.time() - t
        res = fut.result()
        check("cancellation", res < 0 and robot.stopped == 1 and dt_cancel < 1.0,
              "(cancelled after %.2fm, cancel took %.3fs, stop() called %d)" % (-res, dt_cancel, robot.stopped))

        # 3. resource locking serialises wave/wave
        del LOG[:]
        a = robot.wave(); time.sleep(0.05); b = robot.wave()
        a.wait(); b.wait()
        starts = [t for t, e in LOG if e == "wave start"]
        dones = [t for t, e in LOG if e == "wave done"]
        check("lock_serialises", len(starts) == 2 and starts[1] >= dones[0] - 1e-3,
              "(2nd wave started %.2fs after 1st ended)" % (starts[1] - dones[0]))

        # 4. wait=False -> skipped while ARM busy, runs when free
        del LOG[:]
        a = robot.wave(); time.sleep(0.1)
        r_busy = robot.scratch_head().wait()
        a.wait()
        r_free = robot.scratch_head().wait()
        check("lock_nowait_skips", r_busy is None and r_free == "scratched",
              "(busy -> %r, free -> %r)" % (r_busy, r_free))

        # 5. compound resource: left_kick waits for move (WHEELS = LEFT+RIGHT)
        del LOG[:]
        m = robot.move(0.5); time.sleep(0.05); k = robot.left_kick()
        m.wait(); k.wait()
        check("compound_resource", t_of("left_kick start") >= t_of("move(0.5) done") - 1e-3,
              "(left_kick started %.2fs after move ended)" % (t_of("left_kick start") - t_of("move(0.5) done")))

        # 6+7. events trigger an action that cancels a running parent action and its sub-actions
        del LOG[:]
        robot.whenever("bumper", value=True).do(emergency_stop)
        robot.on("battery", below=20.).do(beep)
        p = robot.patrol()
        time.sleep(0.6)
        stopped_before = robot.stopped
        robot.state.battery = 15.
        robot.state.bumper = True      # simulated collision
        p_done = False
        for _ in range(40):
            if p.done():
                p_done = True; break
            time.sleep(0.05)
        robot.state.bumper = False
        time.sleep(0.3)
        events = [e for _, e in LOG]
        check("event_triggers_action", "emergency_stop fired" in events and "beep (battery low)" in events,
              "(timeline: %s)" % " | ".join(events))
        check("subaction_cancelled", p_done and "patrol cancelled" in events
              and any(e.startswith("move(10.0) cancelled") for e in events) and robot.stopped > stopped_before,
              "(patrol done=%s)" % p_done)
        robot.events.close()

        # 8. poses
        robot.state.odom = (2.0, 1.0, math.pi / 2)
        pm = robot.poses
        target_in_base = pm.inframe([1.0, 0., 0., "map"], "base_link")
        back = pm.inframe(target_in_base, "map")
        d = pm.distance([1.0, 0., 0.], "base_link")
        yaw = pm.euler("base_link")[2]
        pan, tilt = pm.pantilt([2.0, 3.0, 1.0], "base_link")
        try:
            pm.test_angular_distance(); angok = True
        except AssertionError:
            angok = False
        ok = (abs(target_in_base["x"] + 1.0) < 1e-6 and abs(target_in_base["y"] - 1.0) < 1e-6
              and abs(back["x"] - 1.0) < 1e-6 and abs(back["y"]) < 1e-6
              and abs(d - math.sqrt(2)) < 1e-6 and abs(yaw - math.pi / 2) < 1e-6
              and abs(pan) < 1e-6 and abs(tilt - math.atan2(1.0, 2.0)) < 1e-6 and angok)
        check("poses_frames", ok, "(map(1,0)->base_link=(%.2f,%.2f), dist=%.4f, yaw=%.4f, pan=%.3f tilt=%.3f)"
              % (target_in_base["x"], target_in_base["y"], d, yaw, pan, tilt))

    n = sum(RESULTS)
    print("[demo] %d/%d checks passed" % (n, len(RESULTS)))
    return n == len(RESULTS)

if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
