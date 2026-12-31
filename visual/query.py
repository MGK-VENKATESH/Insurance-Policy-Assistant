"""One request per process so the encoder releases memory before vision decoding."""
import json
import sys
from .index import encoder, rank
from .store import connect

if __name__ == "__main__":
    req = json.load(sys.stdin)
    backend = req["backend"]
    with connect() as db:
        model = encoder(backend, query_only=True)
        print(json.dumps(rank(db, model, req["policy"], req["question"], backend), allow_nan=False))
