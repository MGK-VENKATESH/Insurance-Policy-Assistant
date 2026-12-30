"""Group simultaneous public-library query embeddings, never their policy results."""
from concurrent.futures import Future
from threading import Condition, Lock


class MicroBatch:
    def __init__(self, encode, size=3, wait=0.003):
        self.encode = encode
        self.size, self.wait = size, wait
        self.condition = Condition()
        self.run = Lock()
        self.pending = []

    def __call__(self, text):
        # One caller owns each group. No worker survives a request or needs shutdown.
        result = Future()
        with self.condition:
            leader = not self.pending
            self.pending.append((text, result))
            if not leader:
                self.condition.notify_all()
            else:
                self.condition.wait_for(lambda: len(self.pending) >= self.size, timeout=self.wait)
                group, self.pending = self.pending, []
        if leader:
            try:
                with self.run:
                    vectors = self.encode([q for q, _ in group])
                if len(vectors) != len(group):
                    raise ValueError('Incomplete embedding batch')
            except Exception as exc:
                for _, future in group:
                    future.set_exception(exc)
            else:
                for (_, future), vector in zip(group, vectors):
                    future.set_result(vector)
        return result.result()
