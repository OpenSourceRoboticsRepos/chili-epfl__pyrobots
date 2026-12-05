# pyRobots (IROS 2015, "PYROBOTS, a toolset for robot executive control") -- headless demo image.
#
# pyRobots is a pure-Python *Python 2.7* library (it uses `import thread`, `basestring`,
# implicit relative imports and overrides `Thread._Thread__bootstrap` to inject the
# cancellation signal), so the image is pinned to the last CPython 2.7 release.
#
# Build:   docker build --progress=plain -t osrr/chili-epfl__pyrobots:demo .
#
# Run the demo (default command; self-terminating, ends with "[demo] RESULT: PASS|FAIL"):
#          docker run --rm --name osrr_pyrobots osrr/chili-epfl__pyrobots:demo
#
# Other entry points:
#          docker run --rm osrr/chili-epfl__pyrobots:demo python /pyrobots/testing/base.py -v   # upstream unittests
#          docker run --rm -it osrr/chili-epfl__pyrobots:demo python                            # REPL with `import robots`
#
# No GPU, no ROS, no data needed. ROS support (supports=ROS) is optional upstream and is not
# installed here (it would need ROS 1 rospy/tf under Python 2).

FROM python:2.7.18-slim-buster

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1

# Runtime deps from setup.py (install_requires=["futures", "numpy"]), pinned to the last py2 releases.
RUN pip install "futures==3.3.0" "numpy==1.16.6"

COPY . /pyrobots
WORKDIR /pyrobots

# setup.py uses distutils; install the package into site-packages, then add the two compatibility
# modules `robots.decorators` / `robots.signals` that README and testing/base.py import but that no
# longer exist in the source tree (they were folded into robots.concurrency / robots.resources).
RUN python setup.py install \
 && SP=$(python -c "import os,robots.concurrency as c; print(os.path.dirname(os.path.dirname(c.__file__)))") \
 && cp docker/shims/decorators.py docker/shims/signals.py "$SP/" \
 && python -c "import robots, robots.decorators, robots.signals; print('pyRobots', robots.__version__)"

CMD ["bash", "/pyrobots/docker/demo/run_demo.sh"]
