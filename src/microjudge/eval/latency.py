"""CPU latency and memory benchmark (gate G4, EXP-007).

Run one verifier per process so peak memory is attributable to it:

    CUDA_VISIBLE_DEVICES= python -m microjudge.eval.latency --verifier minicheck-deberta-v3-large \
        --path data/domain/domain_v0.jsonl --n 40 --out results/latency

Measures model load time, then single-request latency (batch of 1, the interactive case)
on a seeded sample after warm-up, and peak resident memory of the process.
Writes ``<out>/<stamp>_<verifier>_cpu/latency.json``.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def summarize_latencies(seconds) -> dict:
    a = np.asarray(seconds, dtype=float)
    if a.size == 0:
        raise ValueError("no latencies")
    return {
        "n": int(a.size),
        "mean_s": float(a.mean()),
        "p50_s": float(np.percentile(a, 50)),
        "p95_s": float(np.percentile(a, 95)),
        "max_s": float(a.max()),
    }


def peak_rss_mb() -> float:
    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # KB on Linux
    return kb / 1024 if sys.platform != "darwin" else kb / (1024 * 1024)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verifier", required=True)
    ap.add_argument("--path", required=True, help="jsonl examples (e.g. domain_v0.jsonl)")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--threads", type=int, default=None, help="torch CPU threads (default: torch's choice)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="results/latency")
    args = ap.parse_args(argv)

    os.environ.setdefault("TQDM_DISABLE", "1")
    import torch

    if torch.cuda.is_available():
        raise SystemExit("CUDA is visible. Run with CUDA_VISIBLE_DEVICES= (empty) or on a CPU-only session.")
    if args.threads:
        torch.set_num_threads(args.threads)

    from microjudge.schema import load_examples
    from microjudge.verifiers import get_verifier

    examples = load_examples(args.path)
    rng = random.Random(args.seed)
    sample = rng.sample(examples, min(args.n + args.warmup, len(examples)))
    warm, timed = sample[: args.warmup], sample[args.warmup :]

    rss_before = peak_rss_mb()
    t0 = time.perf_counter()
    verifier = get_verifier(args.verifier)
    load_s = time.perf_counter() - t0

    for e in warm:
        verifier.predict_proba([e])
    lat = []
    for e in timed:
        t = time.perf_counter()
        verifier.predict_proba([e])
        lat.append(time.perf_counter() - t)

    words = [len(e.document.split()) + len(e.claim.split()) for e in timed]
    result = {
        "verifier": args.verifier,
        "verifier_info": verifier.info(),
        "dataset": args.path,
        "load_seconds": load_s,
        "latency": summarize_latencies(lat),
        "input_words": {"mean": float(np.mean(words)), "max": int(max(words))},
        "peak_rss_mb": peak_rss_mb(),
        "rss_before_load_mb": rss_before,
        "torch_threads": torch.get_num_threads(),
        "cpu_count": os.cpu_count(),
        "processor": platform.processor() or platform.machine(),
        "platform": platform.platform(),
        "torch": torch.__version__,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "per_example_seconds": lat,
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) / f"{stamp}_{args.verifier}_cpu"
    out.mkdir(parents=True, exist_ok=True)
    (out / "latency.json").write_text(json.dumps(result, indent=2))
    L = result["latency"]
    print(f"{args.verifier} CPU ({result['torch_threads']} threads, {result['cpu_count']} cores): "
          f"p50 {L['p50_s']:.2f}s  p95 {L['p95_s']:.2f}s  mean {L['mean_s']:.2f}s  "
          f"load {load_s:.1f}s  peak RAM {result['peak_rss_mb']:.0f} MB  (n={L['n']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
