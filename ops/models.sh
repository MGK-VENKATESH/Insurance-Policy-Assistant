#!/bin/bash
set -eu
.venv/bin/python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2',revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41')"
mkdir -p .runtime/bge
for f in config.json tokenizer.json tokenizer_config.json special_tokens_map.json sentencepiece.bpe.model model.safetensors; do
 if [ ! -s ".runtime/bge/$f" ]; then
   curl -fLsS "https://huggingface.co/BAAI/bge-reranker-base/resolve/main/$f" -o ".runtime/bge/$f.part"
   mv ".runtime/bge/$f.part" ".runtime/bge/$f"
 fi
done
shasum -a 256 -c config/bge.sha256
