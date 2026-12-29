"""flaky-task: simulates an unreliable external system to demonstrate Job retries.

 FAIL_RATE=0.5   -> fails (exit 1) half the time; Kubernetes retries the pod
                    up to backoffLimit times with exponential back-off.
 FATAL=true      -> exits with code 42; the podFailurePolicy rule FailJob stops
                    the Job immediately with NO retries (e.g. bad configuration).
 WORK_SECONDS    -> how long the simulated work takes."""
import random
import time

from .common import TaskFatal


def run(ctx):
    fail_rate = min(max(ctx.env_float("FAIL_RATE", 0.5), 0.0), 1.0)
    work = ctx.env_float("WORK_SECONDS", 3)
    if ctx.env("FATAL", "false").lower() == "true":
        raise TaskFatal("configuration error (FATAL=true) - retrying will not help")

    ctx.log("calling unreliable service", fail_rate=fail_rate)
    time.sleep(work)
    roll = random.random()
    if roll < fail_rate:
        raise ConnectionError(f"simulated upstream timeout (roll={roll:.2f} < fail_rate={fail_rate})")
    return {"roll": round(roll, 2), "fail_rate": fail_rate, "message": "upstream call succeeded"}
