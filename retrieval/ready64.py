"""Optional one-worker ASGI entry point for a bounded, fully verified library."""
import gc
import os
import resource
import sys
import time

os.environ['POLICY_READY'] = '1'
from app import app
import live_corpus as live
from retrieval.clauses import rules
from retrieval.contract import checked, restriction_index
from retrieval.index import embed, index


def peak_mib():
    # BSD/macOS gives bytes and Linux gives KiB.
    scale = 1024**2 if sys.platform == 'darwin' else 1024
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / scale, 1)


def prepare():
    start = time.perf_counter()
    if len(live.policies) > min(f.cache_info().maxsize for f in (checked, restriction_index, rules, index)):
        raise RuntimeError('Edition count exceeds the ready cache. Use app:app for lazy loading.')
    # Avoid query, retrieval or generation calls. No question packs or uploads.
    embed(['Initialize the local sentence encoder.'])
    initial = peak_mib()
    verified = 0
    for policy in live.policies:
        verified += len(checked(policy))
        rules(policy)
        restriction_index(policy)
        index(policy, 'structure', live.root)
    gc.collect()
    app.state.library_prepared = True
    print('PolicyLens prepared',dict(snapshot=live.snap, editions=len(live.policies),
          verified=verified, seconds=round(time.perf_counter()-start,3),
          encoder_peak_mib=initial, peak_mib=peak_mib()),flush=True)


prepare()
