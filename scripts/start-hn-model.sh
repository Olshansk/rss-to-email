#!/usr/bin/env bash
# Run in a private temporary directory on the job's ephemeral runner.
set -euo pipefail
cd "$(mktemp -d)"
curl -fsSL --max-time 45 https://github.com/ggml-org/llama.cpp/releases/download/b13815/llama-b13815-bin-ubuntu-x64.tar.gz -o llama.tgz
echo 'db354ecef7315d0533835cd1c39cbd8ae2fece6976b3e6af6a8f0871075920ec  llama.tgz' | sha256sum -c
tar xzf llama.tgz --strip-components=1
curl -fsSL --max-time 95 https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf -o model.gguf
echo '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e  model.gguf' | sha256sum -c
env -i PATH="$PATH" RUNNER_TRACKING_ID="${RUNNER_TRACKING_ID:-}" ./llama-server -m model.gguf -c 4096 -np 1 -t 4 --host 127.0.0.1 --port 18081 >server.log 2>&1 &
pid=$!
for attempt in {1..20}; do
    kill -0 "$pid"
    if curl --noproxy '*' -fs --max-time 1 http://127.0.0.1:18081/health >/dev/null; then
        exit 0
    fi
    sleep 1
done
exit 1
