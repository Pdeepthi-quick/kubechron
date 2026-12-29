"""batch-processor: one shard of a parallel Indexed Job.

Kubernetes runs `completions` pods (at most `parallelism` at a time) and gives
each one a unique JOB_COMPLETION_INDEX. Each pod analyses its own slice of a
large number range (prime search = CPU work you can watch), writes a part
file, and the last pod to finish merges all parts into one summary."""
import json
import math
import time

from .common import BATCH_DIR


def _is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def run(ctx):
    index = int(ctx.index or 0)
    shards = ctx.env_int("TOTAL_SHARDS", 1)
    shard_size = ctx.env_int("SHARD_SIZE", 200000)
    start, end = index * shard_size, (index + 1) * shard_size

    out_dir = BATCH_DIR / ctx.job_name
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx.log("shard started", shard=index, of=shards, range=[start, end])

    t0 = time.monotonic()
    primes, largest = 0, None
    for n in range(start, end):
        if _is_prime(n):
            primes += 1
            largest = n
    secs = round(time.monotonic() - t0, 2)

    part = {"shard": index, "range": [start, end], "primes": primes, "largest": largest,
            "seconds": secs, "pod": ctx.pod_name}
    (out_dir / f"part-{index:03d}.json").write_text(json.dumps(part))
    ctx.log("shard finished", **part)

    # Merge step: whichever pod sees all parts present writes the combined result
    parts = sorted(out_dir.glob("part-*.json"))
    result = {"shard": index, "primes": primes, "seconds": secs}
    if len(parts) >= shards:
        data = [json.loads(p.read_text()) for p in parts]
        merged = {"job": ctx.job_name, "shards": len(data),
                  "range": [0, shards * shard_size],
                  "total_primes": sum(d["primes"] for d in data),
                  "largest_prime": max((d["largest"] or 0) for d in data),
                  "cpu_seconds": round(sum(d["seconds"] for d in data), 2),
                  "pods": sorted({d["pod"] for d in data})}
        (out_dir / "result.json").write_text(json.dumps(merged, indent=2))
        ctx.log("all shards merged", **merged)
        result.update(merged_total_primes=merged["total_primes"], artifact=f"batch/{ctx.job_name}/result.json")
    return result
