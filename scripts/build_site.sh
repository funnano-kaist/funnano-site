#!/usr/bin/env bash
# 공개 사이트와 미리보기 사이트를 한 번에 만든다. 사용: build_site.sh <사이트 주소> <published 폴더> <결과 폴더>
#   <결과>/          공개 사이트  ← published 브랜치 ("공개하기"를 누른 시점의 내용)
#   <결과>/preview/  미리보기     ← 지금 폴더 (main, 저장한 내용 전부)
set -euo pipefail
BASE="${1%/}"; PUB="$2"; OUT="$3"; HUGO="${HUGO:-hugo}"
cd "$(dirname "$0")/.."

"$HUGO" --gc --source "$PUB" --baseURL "$BASE/" --destination "$OUT"
rm -rf "$OUT/draft-preview"          # 비공개 초안은 미리보기 사이트에만

export HUGO_PARAMS_PREVIEW=true
export HUGO_PARAMS_PENDING="$(python scripts/pending_changes.py "$PUB")"
"$HUGO" --gc --baseURL "$BASE/preview/" --destination "$OUT/preview"
rm -f "$OUT/preview/sitemap.xml"     # 검색에 안 잡히게 (페이지마다 noindex도 있음)
echo "공개 전 변경: ${HUGO_PARAMS_PENDING:-없음}"
