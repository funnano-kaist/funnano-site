"""주간 논문 수집 (A06) — 계획: 01_docs/60_renewal/static-site-plan.md §4

1. OpenAlex에서 교수님 저자 ID(A5070867893)로 최근 논문 조회 (지난 확인일 - 60일부터)
2. 거르기: 이미 있는 DOI · 프리프린트 · 정정·사과문
3. Crossref로 제목·저널명·온라인 게재일 확인
4. 저자: 논문 순서 그대로, 교신저자에 * (공동1저자 †는 자동 판정 불가 → 확인할 일에 남김)
5. data/publications/에 draft: true(비공개)로 추가
6. 결과가 없어도 data/fetch_state.yaml에 마지막 확인일 기록

키·비밀번호가 필요 없다 (OpenAlex·Crossref 공개 API).
실행: python scripts/fetch_publications.py [--dry-run | --pending]
  --pending  새로 찾지 않고, 이미 들어와 있는 비공개 초안 목록만 만든다 (다시 알림용)
"""
import datetime
import glob
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB_DIR = os.path.join(ROOT, "data", "publications")
STATE = os.path.join(ROOT, "data", "fetch_state.yaml")
AUTHOR_ID = "A5070867893"          # KAIST 정연식 교수님 (ORCID 0000-0002-7709-8347) — 동명이인 4명과 구분
UA = {"User-Agent": "funnano-site-publication-check/1.0"}
LOOKBACK_DAYS = 60
FIRST_RUN_DAYS = 180
KEEP_TYPES = {"article", "review", "letter", "book-chapter"}
PREPRINT_PREFIXES = ("10.21203/", "10.2139/", "10.26434/", "10.48550/", "10.1101/", "10.22541/", "10.20944/", "10.31219/")
COVER_TITLE = re.compile(r"\([^()]*\s\d{1,2}/\d{4}\)\s*$")  # "… (Adv. Mater. 10/2026)" = 표지 소개
SKIP_TITLE = re.compile(r"^\s*(correction|corrigendum|erratum|retraction|author correction|publisher correction|expression of concern)\b", re.I)
TODO = ["공동1저자(†) 확인 — 1저자에게 묻기", "대표 그림(Fig. 1 또는 TOC) 받아서 올리기 — 파일 이름은 이 논문 파일 이름과 같게", "교신저자(*) 한 번 확인"]
DRY = "--dry-run" in sys.argv


def get_json(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:  # 일시적 오류는 다시 시도
            if i == tries - 1:
                raise
            print(f"  다시 시도 ({e})")
            time.sleep(3 * (i + 1))


def norm_doi(d):
    d = (d or "").strip().lower()
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)


def plain_hyphen(t):
    return re.sub("[\u2010\u2011]", "-", t)  # 특수 하이픈 → 일반 "-" (기존 데이터와 같게)


def clean_title(t):
    t = plain_hyphen(html.unescape(t or ""))
    t = re.sub(r"<(?!/?(sub|sup)>)[^>]+>", "", t)  # <sub>, <sup>만 남김
    # Crossref는 "Cu\n  <sub>2</sub>\n  O"처럼 줄을 바꿔 준다 → "Cu<sub>2</sub>O"
    t = re.sub(r"\s*\n\s*(?=</?su[bp]>)", "", t)
    t = re.sub(r"(?<=<su[bp]>)\s*\n\s*|(?<=</su[bp]>)\s*\n\s*", "", t)
    return " ".join(t.split())


def crossref_date(msg):
    for k in ("published-online", "published-print", "issued", "published"):
        parts = (msg.get(k) or {}).get("date-parts") or []
        if parts and parts[0] and len(parts[0]) == 3:
            y, m, d = parts[0]
            return datetime.date(y, m, d)
    return None


def write_report(title, intro, items):
    """GitHub 이슈 제목·본문과 출력값을 만든다. items = [(파일 경로, 논문 기록)]"""
    lines = [intro, ""]
    for path, rec in items:
        lines.append(f"- [ ] **{rec['title']}** — *{rec['journal']}*, {rec['date']} · https://doi.org/{rec['doi']} · `data/publications/{os.path.basename(path)}`")
    lines += ["", "### 할 일 (편마다)",
              "1. 1저자에게 공동1저자 여부와 대표 그림 원본을 받는다 (D11).",
              "2. [Pages CMS](https://app.pagescms.org/) → Publications에서 해당 논문을 열어 저자 이름 뒤에 † 추가, 그림 올리기, 교신저자 * 확인. "
              "그림 파일 이름은 올리기 전에 논문 파일 이름과 같게 바꾼다 (예 `data/publications/2026-adfm-79687.yaml` → `2026-adfm-79687.jpg`).",
              "3. **비공개 (초안)** 를 끄고 확인할 일을 지운 뒤 저장 → 1–2분 뒤 [미리보기](https://funnano-kaist.github.io/funnano-site/preview/publications/)에서 확인 → Pages CMS 왼쪽 메뉴의 **공개하기**.",
              "", "다 끝나면 이 이슈를 닫는다."]
    summary = "\n".join(lines)
    if os.environ.get("FETCH_SUMMARY"):
        with open(os.environ["FETCH_SUMMARY"], "w", encoding="utf-8") as f:
            f.write(summary + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"new_count={len(items)}\nissue_title={title}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary + "\n")


def pending():
    items = []
    for f in sorted(glob.glob(os.path.join(PUB_DIR, "*.yaml"))):
        d = yaml.safe_load(open(f, encoding="utf-8")) or {}
        if d.get("draft"):
            items.append((f, {k: d.get(k) or "" for k in ("title", "journal", "date", "doi")}))
    write_report(f"확인 대기 중인 논문 {len(items)}편",
                 f"비공개 초안 **{len(items)}편**이 확인을 기다리고 있습니다.", items)
    print(f"확인 대기 초안 {len(items)}편")


def main():
    today = datetime.date.today()
    state = {}
    if os.path.exists(STATE):
        state = yaml.safe_load(open(STATE, encoding="utf-8")) or {}
    last = state.get("last_checked")
    if isinstance(last, str):
        last = datetime.date.fromisoformat(last)
    since = (last - datetime.timedelta(days=LOOKBACK_DAYS)) if last else today - datetime.timedelta(days=FIRST_RUN_DAYS)

    existing = set()
    for f in glob.glob(os.path.join(PUB_DIR, "*.yaml")):
        d = yaml.safe_load(open(f, encoding="utf-8")) or {}
        if d.get("doi"):
            existing.add(norm_doi(d["doi"]))

    url = ("https://api.openalex.org/works?" + urllib.parse.urlencode({
        "filter": f"author.id:{AUTHOR_ID},from_publication_date:{since.isoformat()}",
        "per-page": "100",
        "select": "id,doi,title,publication_date,type,authorships,primary_location",
    }))
    works = get_json(url).get("results", [])
    print(f"OpenAlex: {since} 이후 {len(works)}건")

    added, skipped = [], []
    for w in works:
        doi = norm_doi(w.get("doi"))
        title0 = w.get("title") or ""
        why = None
        if not doi:
            why = "DOI 없음"
        elif doi in existing:
            why = "이미 있음"
        elif doi.startswith(PREPRINT_PREFIXES) or w.get("type") == "preprint":
            why = "프리프린트"
        elif w.get("type") not in KEEP_TYPES:
            why = f"종류 {w.get('type')}"
        elif SKIP_TITLE.match(title0):
            why = "정정·사과문"
        elif COVER_TITLE.search(title0):
            why = "표지 소개"
        if why:
            skipped.append((why, title0[:60], doi))
            continue

        msg = {}
        try:
            msg = get_json("https://api.crossref.org/works/" + urllib.parse.quote(doi)).get("message", {})
        except Exception as e:
            print(f"  Crossref 실패 {doi}: {e}")
        title = clean_title((msg.get("title") or [title0])[0])
        journal = html.unescape((msg.get("container-title") or [""])[0]) or \
            (((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "")
        date = crossref_date(msg) or datetime.date.fromisoformat(w["publication_date"])

        auths = w.get("authorships") or []  # OpenAlex 순서 = 논문 순서
        names = []
        for a in auths:
            n = plain_hyphen((a.get("raw_author_name") or (a.get("author") or {}).get("display_name") or "").strip())
            if n:
                names.append(n + ("*" if a.get("is_corresponding") else ""))
        todo = list(TODO)
        if not names:
            todo.insert(0, "저자 입력 (자동으로 못 가져옴)")
        if not journal:
            todo.insert(0, "저널명 입력")

        tail = re.sub(r"[^a-z0-9]+", "-", doi.split("/", 1)[1]).strip("-")
        path = os.path.join(PUB_DIR, f"{date.year}-{tail}.yaml")
        rec = {
            "draft": True,
            "todo": todo,
            "title": title,
            "journal": journal,
            "date": date.isoformat(),
            "authors": ", ".join(names),
            "doi": doi,
            "seq": 100000,
            "source": "openalex",
        }
        added.append((path, rec))
        existing.add(doi)

    for path, rec in added:
        print(f"+ {os.path.basename(path)} — {rec['title'][:70]}")
        if not DRY:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                yaml.safe_dump(rec, f, allow_unicode=True, sort_keys=False, width=1000)
    for why, t, doi in skipped:
        if why != "이미 있음":
            print(f"  건너뜀 ({why}): {t} {doi}")

    state = {"last_checked": today.isoformat(), "checked_from": since.isoformat(),
             "found": len(works), "added": len(added)}
    if not DRY:
        with open(STATE, "w", encoding="utf-8", newline="\n") as f:
            f.write("# 주간 논문 수집 기록 (scripts/fetch_publications.py가 매주 고침)\n")
            yaml.safe_dump(state, f, allow_unicode=True, sort_keys=False)

    write_report(f"새 논문 {len(added)}편 확인 필요",
                 f"OpenAlex에서 {since} 이후 논문을 확인했습니다. **새 논문 {len(added)}편**이 비공개 초안으로 들어왔습니다.", added)
    print(f"새 논문 {len(added)}편{' (시험 실행 — 파일 안 씀)' if DRY else ''}")


if __name__ == "__main__":
    pending() if "--pending" in sys.argv else main()
