"""공개 사이트(published 브랜치)와 지금 저장된 내용(main)의 차이를 한 줄로 요약한다. 미리보기 사이트 안내 띠에 쓴다.

실행: python scripts/pending_changes.py <published 폴더>   → 예: "논문 1 · News 2"  (차이가 없으면 빈 줄)
화면에 안 나오는 것(비공개 초안, 수집 기록, 폼 정의, 문서)은 세지 않는다.
"""
import filecmp
import os
import sys

import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

NEW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.path.abspath(sys.argv[1])
KINDS = [("data/publications", "논문"), ("content/news", "News"), ("content/gallery", "Gallery"),
         ("content/research", "Research"), ("content/publications", "디자인·설정"), ("content/_index.md", "Home"),
         ("content", "People"), ("data/fetch_state.yaml", None), ("data", "People"), ("static/uploads", "사진"),
         ("static", "디자인·설정"), ("layouts", "디자인·설정"), ("hugo.toml", "디자인·설정")]


def files(root):
    out = set()
    for top in ("content", "data", "static", "layouts"):
        for d, _, names in os.walk(os.path.join(root, top)):
            out |= {os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in names}
    if os.path.exists(os.path.join(root, "hugo.toml")):
        out.add("hugo.toml")
    return out


def hidden(root, f):
    """없거나 비공개 초안이면 True"""
    p = os.path.join(root, f)
    return not os.path.exists(p) or bool((yaml.safe_load(open(p, encoding="utf-8")) or {}).get("draft"))


def main():
    new, old, count = files(NEW), files(OLD), {}
    for f in new | old:
        if f in new and f in old and filecmp.cmp(os.path.join(NEW, f), os.path.join(OLD, f), shallow=False):
            continue
        kind = next((k for p, k in KINDS if f == p or f.startswith(p + "/")), None)
        if f.startswith("data/publications/") and hidden(NEW, f) and hidden(OLD, f):
            continue  # 공개해도 화면이 안 바뀐다
        if kind == "사진" and f not in old:
            continue  # 새 사진은 글·논문이 바뀐 것으로 이미 센다
        if kind:
            count[kind] = count.get(kind, 0) + 1
    order = list(dict.fromkeys(k for _, k in KINDS if k))
    print(" · ".join(f"{k} {count[k]}" for k in order if k in count))


if __name__ == "__main__":
    main()
