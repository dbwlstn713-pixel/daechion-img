#!/usr/bin/env bash
# 클라우드 루틴 준비: playwright·pillow 설치, KaTeX 를 /tmp/katex 로 받기. 이미 있으면 건너뛴다.
# 브라우저는 미리 설치된 Chromium 만 쓴다(playwright install 하지 않음).
set -e
if python -c "import playwright, PIL" 2>/dev/null; then
  echo "pip: 이미 있음"
else
  pip install -q playwright pillow
fi
KATEX_VER="${KATEX_VER:-0.16.11}"
if [ -f /tmp/katex/package/dist/katex.min.js ]; then
  echo "katex: 이미 있음"
else
  mkdir -p /tmp/katex
  curl -sf "https://registry.npmjs.org/katex/-/katex-${KATEX_VER}.tgz" -o /tmp/katex/katex.tgz
  tar -xzf /tmp/katex/katex.tgz -C /tmp/katex
  test -f /tmp/katex/package/dist/katex.min.js
  echo "katex: ${KATEX_VER} 받음"
fi
if [ -z "$CHROMIUM" ] && [ ! -e /opt/pw-browsers/chromium ]; then
  echo "주의: /opt/pw-browsers/chromium 없음 — CHROMIUM 환경변수로 브라우저 경로를 지정하세요"
fi
echo "준비 끝 (KATEX_DIR 기본 /tmp/katex/package/dist)"
