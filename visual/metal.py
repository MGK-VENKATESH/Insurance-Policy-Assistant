"""ColPali v1.3 inference on 8 GB Apple Silicon. No language-model logits.
Use the engine's exact processing, bidirectional prefix attention and 128-D head.
Quantize only the Gemma matrices, with a separate cache per layer to limit RAM.
"""
import json
from pathlib import Path
import numpy as np
import mlx.core as mx
import mlx.nn as nn
from .store import MODELS

BASE=MODELS/"colpali"
CACHE=MODELS/"metal-v13-q4"
LANG="model.language_model.model."
VIS="model.vision_tower.vision_model."

def convert():
    import struct
    CACHE.mkdir(parents=True,exist_ok=True)
    # Read one tensor at a time. Safetensors offsets are relative to the data section.
    for path in sorted(BASE.glob("model-*.safetensors")):
        with path.open("rb") as f:
            length=struct.unpack("<Q",f.read(8))[0]
            entries=json.loads(f.read(length))
            for key,info in entries.items():
                if key=="__metadata__":
                    continue
                out=CACHE/(key+".safetensors")
                if out.is_file():
                    continue
                start,end=info["data_offsets"]
                f.seek(8+length+start)
                if info["dtype"]!="BF16":
                    raise ValueError(f"Expected BF16 for {key}")
                # Stream the very large vocabulary as separate row blocks.
                width=info["shape"][-1]
                chunks=range(start,end,2*width*4096) if "embed_tokens" in key else [start]
                parts=[]
                for i in chunks:
                    size=min(end-i,2*width*4096) if len(chunks)>1 else end-start
                    a=mx.array(np.frombuffer(f.read(size),dtype=np.uint16)).view(mx.bfloat16)
                    a=a.reshape(-1,width) if len(chunks)>1 else a.reshape(info["shape"])
                    if key.startswith(LANG) and a.ndim==2:
                        part=mx.quantize(a,group_size=64,bits=4)
                    else:
                        part=(a,)
                    mx.eval(*part)
                    parts.append(part)
                vals={str(i): mx.concatenate(t) if len(t)>1 else t[0] for i,t in enumerate(zip(*parts))}
                tmp=out.with_suffix(".tmp.safetensors")
                mx.save_safetensors(str(tmp),vals)
                tmp.replace(out)
                mx.clear_cache()
    if not (CACHE/"custom_text_proj.weight.safetensors").exists():
        raise FileNotFoundError("Run ops/v7_models.py before conversion.")

class Encoder:
    def __init__(self,query_only=False):
        from colpali_engine.models import ColPaliProcessor
        self.proc=ColPaliProcessor.from_pretrained(str(BASE),local_files_only=True)
        keys=json.loads((BASE/"model.safetensors.index.json").read_text())["weight_map"]
        self.w={}
        for k in keys:
            if query_only and k.startswith((VIS,"model.multi_modal_projector.")):
                continue
            d=mx.load(str(CACHE/(k+".safetensors")))
            self.w[k]=tuple(d[str(i)] for i in range(len(d)))
        mx.set_cache_limit(160*1024**2)

    def linear(self,x,name):
        params=self.w[name+".weight"]
        y=mx.quantized_matmul(x,*params,group_size=64,bits=4) if len(params)>1 else x@params[0].T
        bias=self.w.get(name+".bias")
        return y+bias[0] if bias else y

    def attention(self,x,prefix,vision):
        batch,n,_=x.shape
        dim=72 if vision else 256
        q,k,v=[self.linear(x,prefix+t+"_proj").reshape(batch,n,-1,dim).transpose(0,2,1,3) for t in "qkv"]
        if not vision:
            q,k=[mx.fast.rope(t,dim,traditional=False,base=10000,scale=1.,offset=1) for t in (q,k)]
        a=mx.fast.scaled_dot_product_attention(q,k,v,scale=dim**-.5)
        return self.linear(a.transpose(0,2,1,3).reshape(batch,n,-1),prefix+("out_proj" if vision else "o_proj"))

    def vision(self,pixels):
        def norm(x,p):
            return mx.fast.layer_norm(x,self.w[p+".weight"][0],self.w[p+".bias"][0],1e-6)
        p=VIS+"embeddings.patch_embedding"
        weight=self.w[p+".weight"][0].transpose(0,2,3,1)
        x=mx.conv2d(pixels,weight,stride=14).reshape(1,1024,1152)+self.w[p+".bias"][0]
        x=x+self.w[VIS+"embeddings.position_embedding.weight"][0]
        for i in range(27):
            p=VIS+f"encoder.layers.{i}."
            x=x+self.attention(norm(x,p+"layer_norm1"),p+"self_attn.",True)
            z=self.linear(norm(x,p+"layer_norm2"),p+"mlp.fc1")
            x=x+self.linear(nn.gelu_approx(z),p+"mlp.fc2")
            # Let Metal queue vision blocks. The first language sync also
            # consumes the projected image, so no CPU barrier is needed here.
        return self.linear(norm(x,VIS+"post_layernorm"),"model.multi_modal_projector.linear")

    def encode(self,question=None,image=None):
        if image is not None:
            b=self.proc.process_images([image])
            pixels=mx.array(b.pixel_values.numpy()).transpose(0,2,3,1).astype(mx.bfloat16)
            visual=self.vision(pixels)
        else:
            b=self.proc.process_queries([question])
        ids=mx.array(b.input_ids.numpy()[:,1024 if image is not None else 0:].astype(np.int32))
        args=[a[ids] for a in self.w[LANG+"embed_tokens.weight"]]
        x=mx.dequantize(*args,group_size=64,bits=4)*mx.array(2048**.5,mx.bfloat16)
        if image is not None:
            x=mx.concatenate([visual,x],axis=1)
        def norm(x,name):
            return mx.fast.rms_norm(x,1+self.w[name+".weight"][0],1e-6)
        for i in range(18):
            p=LANG+f"layers.{i}."
            x=x+self.attention(norm(x,p+"input_layernorm"),p+"self_attn.",False)
            z=norm(x,p+"post_attention_layernorm")
            h=nn.gelu_approx(self.linear(z,p+"mlp.gate_proj"))*self.linear(z,p+"mlp.up_proj")
            x=x+self.linear(h,p+"mlp.down_proj")
            # Three syncs instead of one per layer. The last releases intermediates.
            if i in (1,9,17):
                mx.eval(x)
        x=self.linear(norm(x,LANG+"norm"),"custom_text_proj")[0].astype(mx.float32)
        return np.array(x/mx.linalg.norm(x,axis=-1,keepdims=True))

if __name__=="__main__":
    convert()
