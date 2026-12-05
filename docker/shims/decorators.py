# coding=utf-8
# Replication shim (not upstream): README.md and testing/base.py use `robots.decorators`,
# which the current source tree no longer provides. Re-export the decorators.
from robots.concurrency.action import action
from robots.resources.lock import lock
