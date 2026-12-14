"""Operator-controlled socket inactivity budget for reviewed scientific APIs.

Slow responses may finish without replaying the request. This is not a wall
clock deadline: the hosting platform still imposes its execution limit.
Arbitrary web reads and archive retrievals retain their existing budgets.
"""
import os

WAIT_FLAG = "OFFICE_RESEARCH_WAIT_SECONDS"
DEFAULT_WAIT = 45
MIN_WAIT = 15
MAX_WAIT = 60

def research_wait(env=None):
    value = (os.environ if env is None else env).get(WAIT_FLAG, str(DEFAULT_WAIT))
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal() or len(value) > 3:
        return DEFAULT_WAIT
    return max(MIN_WAIT, min(MAX_WAIT, int(value)))
