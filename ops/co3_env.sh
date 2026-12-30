# Source only from the root of the academic copy. Keep all working state local.
umask 077
export HF_HOME="$PWD/.runtime/co3-models/huggingface"
export HF_HUB_CACHE="$HF_HOME/hub" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 TOKENIZERS_PARALLELISM=false
export POLICY_DB="$PWD/.runtime/co3-work/chat.sqlite"
export POLICY_REVIEW_DIR="$PWD/.runtime/co3-work/reviews"
export POLICY_PORT=8230
export OLLAMA_MODELS="$PWD/.runtime/co3-models/ollama"
export OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1
export XDG_CACHE_HOME="$PWD/.runtime/co3-work/cache"
export MPLCONFIGDIR="$XDG_CACHE_HOME/mpl" NUMBA_CACHE_DIR="$XDG_CACHE_HOME/numba"
unset PYTHONPATH PYTHONHOME TRANSFORMERS_CACHE SENTENCE_TRANSFORMERS_HOME
unset NEO4J_CONF NEO4J_HOME POLICY_LOAD_PORT
# A second source in the prepared launcher must retain the optional local backend.
if [[ ${POLICY_BM25S65:-0} == 1 ]]; then export PYTHONPATH="$PWD/.runtime/v65/tools"; fi
if [[ -x /opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home/bin/java ]]; then
    export JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
fi
if [[ ! -s "$POLICY_DB" || ! -s "$POLICY_REVIEW_DIR/$(cat data/active)/review.sqlite" ]]; then
    echo 'CO3 working stores are missing. Use the preserved local package.' >&2
    exit 1
fi
