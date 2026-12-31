"""Serial warm workers for local evaluation. Use the same ranker and vision reader as /ask."""
import json
import sys


def serve():
    from visual.index import encoder,rank
    from visual.store import connect
    from visual.vision import Reader
    model=reader=None
    for line in sys.stdin:
        request=json.loads(line)
        try:
            if request["task"]=="query":
                model=model or encoder(request["backend"],query_only=True)
                with connect() as db:
                    output=rank(db,model,request["policy"],request["question"],request["backend"])
            elif request["task"]=="vision":
                reader=reader or Reader()
                text=reader.read(request["paths"],request["question"],request["evidence"],request.get("focus"))
                output={"readback":text,"image_tokens":reader.image_tokens}
            else:
                raise ValueError("Unknown worker task")
            print(json.dumps(output,allow_nan=False),flush=True)
        except Exception as exc:
            print(json.dumps({"error":type(exc).__name__}),flush=True)


class WarmWorker:
    process=None

    def __call__(self,task,payload):
        from agent.visual7 import PYTHON,ROOT
        import subprocess,os,select
        if not self.process:
            env=dict(os.environ,HF_HOME=str(ROOT.parent.resolve()/"cache"),HF_HUB_OFFLINE="1",
                     TRANSFORMERS_OFFLINE="1",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="2")
            env.pop("PYTHONPATH",None)
            self.process=subprocess.Popen([str(PYTHON),"-B","-m","eval.v81.worker"],env=env,text=True,
                                          stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        p=self.process
        p.stdin.write(json.dumps(dict(task=task,**payload))+"\n")
        p.stdin.flush()
        if not select.select([p.stdout],[],[],120)[0]:
            self.close()
            raise TimeoutError("Visual worker timed out")
        reply=json.loads(p.stdout.readline())
        if isinstance(reply,dict) and reply.get("error"):
            raise OSError(reply["error"])
        return reply

    def close(self):
        import subprocess
        if self.process:
            p,self.process=self.process,None
            p.stdin.close()
            try:
                p.wait(timeout=4)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait(timeout=10)
            p.stdout.close()


if __name__=="__main__":
    serve()
