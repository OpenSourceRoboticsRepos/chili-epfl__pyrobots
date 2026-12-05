# coding=utf-8
# Replication shim (not upstream): README.md and testing/base.py use `robots.signals`.
from robots.concurrency.signals import ActionCancelled, ActionPaused
