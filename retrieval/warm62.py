"""Optional ASGI entry point for operators with a known set of hot editions."""
import os
import time
import gc

from app import app
from retrieval.clauses import rules
from retrieval.contract import checked
from retrieval.index import encoder, index
import live_corpus as live


def warm(raw):
    # Only IDs are accepted. No questions, predictions, relevance labels or
    # candidate rankings are read. Limit memory on the 8 GB research Mac.
    policies = list(dict.fromkeys(p.strip() for p in raw.split(",") if p.strip()))
    if len(policies) > 24 or not set(policies).issubset(live.policies):
        raise ValueError("Choose up to 24 active edition IDs for POLICY_WARM_EDITIONS.")
    if not policies:
        return
    start = time.perf_counter()
    encoder()
    for policy in policies:
        index(policy, "structure", live.root)
        checked(policy)
        rules(policy)
    print(f"Prepared {len(policies)} editions in {time.perf_counter() - start:.3f} s.", flush=True)


def prepare_server():
    editions = os.getenv("POLICY_WARM_EDITIONS", "")
    warm(editions)
    if editions and os.getenv("POLICY_WARM_INFERENCE") == "1":
        # Exercise CPU kernels before the first request. Never preload a user
        # query, answer or retrieval result. Keep normal cyclic GC enabled.
        from retrieval.index import embed
        embed(["Initialize the local sentence encoder."])
        gc.collect()
        gc.freeze()

prepare_server()
