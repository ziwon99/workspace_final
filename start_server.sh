#!/usr/bin/env bash
# llama-server 기동. 사용: bash start_server.sh [병렬 슬롯 수, 기본 1]
NP=${1:-1}
PORT=${PORT:-8080}        # 24시간 목표: 맞춤 학습 모델은 PORT=8081 MODEL=/root/models/custom-Q4_K_M.gguf
# CP2·CP3 대체안: 0.8B(골든 8/12)에서 같은 계열 4B로 교체. 0.8B는 MODEL=/root/models/q08-Q8_0.gguf
MODEL=${MODEL:-$(ls /root/hf/hub/models--unsloth--Qwen3.5-4B-GGUF/snapshots/*/Qwen3.5-4B-Q4_K_M.gguf)}
# 12시간 목표(L5): MMPROJ=1 이면 같은 4B 모델에 이미지 인코더(mmproj)를 붙여 VLM으로 씀
MMPROJ_ARG=""
if [ "${MMPROJ:-0}" = "1" ]; then
  MMPROJ_ARG="--mmproj $(ls /root/hf/hub/models--unsloth--Qwen3.5-4B-GGUF/snapshots/*/mmproj-F16.gguf)"
fi
CTX=$((4096 * NP))        # 슬롯마다 4096 토큰 문맥
# 같은 포트를 쓰는 기존 서버를 내리고 포트가 빌 때까지 기다림
OLD=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u)
[ -n "$OLD" ] && kill $OLD
for i in $(seq 1 30); do ss -ltn | grep -q ":$PORT " || break; sleep 1; done
mkdir -p "$(dirname "$0")/logs"
nohup /root/llama.cpp/build/bin/llama-server -m "$MODEL" --port $PORT -ngl 99 \
  -c $CTX -np $NP $MMPROJ_ARG --jinja --seed 42 --reasoning-budget 0 \
  > "$(dirname "$0")/logs/llama_${PORT}_np$NP.log" 2>&1 &
for i in $(seq 1 90); do curl -s localhost:$PORT/health | grep -q ok && { echo "ready np=$NP model=$(basename $MODEL)"; exit 0; }
  kill -0 $! 2>/dev/null || break; sleep 1; done
echo "server failed"; tail -5 "$(dirname "$0")/logs/llama_${PORT}_np$NP.log"; exit 1
