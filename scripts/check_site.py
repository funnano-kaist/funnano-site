"""저장할 때마다 도는 검사 (A12). 문제가 있으면 목록을 보여 주고 실패(exit 1) → 배포가 멈춘다.

검사: YAML 문법 · 논문 필수 항목·날짜 형식·DOI 중복 · 없는 이미지 · 글 머리말(front matter) 형식
      · 사진 파일 이름 규칙 (README "사진 파일 이름" — 어긋나면 경고만).
실행: python scripts/check_site.py   (저장소 맨 위 폴더에서)
"""
import datetime
import glob
import os
import re
import sys
import urllib.parse

import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors, warnings = [], []


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def load_yaml(path, text=None):
    try:
        return yaml.safe_load(text if text is not None else open(path, encoding="utf-8").read())
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" (줄 {mark.line + 1})" if mark else ""
        errors.append(f"{rel(path)}{where}: YAML 문법 오류 — {getattr(e, 'problem', e)}")
        return None
    except ValueError as e:  # 2026-13-01처럼 없는 날짜
        errors.append(f"{rel(path)}: 값 오류 (날짜 등) — {e}")
        return None


def image_exists(url):
    """'/uploads/2026/11/a.jpg' 같은 사이트 주소가 static/에 있는지."""
    if not url or not url.startswith("/") or url.startswith("//"):
        return True  # 외부 주소는 검사하지 않음
    path = urllib.parse.unquote(url.split("?")[0].split("#")[0])
    return os.path.isfile(os.path.join(ROOT, "static", path.lstrip("/")))


def check_image(path, url, what="이미지"):
    if url and not image_exists(url):
        errors.append(f"{rel(path)}: {what} 파일이 없음 — {url}")


def is_date(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return True
    return isinstance(v, str) and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)) and _valid(v)


def _valid(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


# ---------- 논문 ----------
dois = {}
for path in sorted(glob.glob(os.path.join(ROOT, "data", "publications", "*.yaml"))):
    d = load_yaml(path)
    if d is None:
        continue
    if not isinstance(d, dict):
        errors.append(f"{rel(path)}: 논문 파일 형식이 아님")
        continue
    for k in ("title", "journal", "date", "authors"):
        if not d.get(k):
            errors.append(f"{rel(path)}: '{k}' 항목이 비어 있음")
    if d.get("date") and not is_date(d["date"]):
        errors.append(f"{rel(path)}: 날짜는 YYYY-MM-DD 형식이어야 함 — {d['date']!r}")
    if not d.get("doi") and not d.get("url") and not d.get("draft"):
        warnings.append(f"{rel(path)}: DOI도 링크도 없음 ([Link]가 안 보임)")
    if d.get("doi"):
        doi = str(d["doi"]).strip().lower()
        if doi.startswith("http") or doi.startswith("doi:"):
            errors.append(f"{rel(path)}: doi에는 주소 말고 '10.'으로 시작하는 번호만 — {d['doi']}")
        if doi in dois:
            errors.append(f"{rel(path)}: DOI가 {dois[doi]}와 겹침 — {d['doi']}")
        dois[doi] = rel(path)
    if "seq" in d and not isinstance(d["seq"], int):
        errors.append(f"{rel(path)}: seq는 숫자여야 함")
    for k in ("bold_extra", "bold_skip", "todo"):
        if k in d and d[k] is not None and not isinstance(d[k], list):
            errors.append(f"{rel(path)}: {k}는 목록이어야 함 (예: [이름])")
    check_image(path, d.get("image"), "그림")
    if not d.get("draft") and d.get("todo"):
        warnings.append(f"{rel(path)}: 공개 상태인데 확인할 일(todo)이 남아 있음 — {d['todo']}")

# ---------- 사람 ----------
for name in ("members", "alumni"):
    path = os.path.join(ROOT, "data", f"{name}.yaml")
    d = load_yaml(path)
    if d is None:
        continue
    for g in (d or {}).get("groups", []) or []:
        if not g.get("title"):
            errors.append(f"{rel(path)}: 구분 제목(title)이 빈 그룹이 있음")
        for p in g.get("people", []) or []:
            if not p.get("name"):
                errors.append(f"{rel(path)}: 이름이 빈 사람이 있음 ({g.get('title')})")
            check_image(path, p.get("photo"), f"{p.get('name')} 사진")
path = os.path.join(ROOT, "data", "pi.yaml")
pi = load_yaml(path)
if pi:
    check_image(path, pi.get("photo"), "교수님 사진")
for path in glob.glob(os.path.join(ROOT, "data", "*.yaml")):
    if os.path.basename(path) not in ("members.yaml", "alumni.yaml", "pi.yaml"):
        load_yaml(path)

# ---------- 글 (News·Gallery·Research·페이지) ----------
for path in sorted(glob.glob(os.path.join(ROOT, "content", "**", "*.md"), recursive=True)):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        errors.append(f"{rel(path)}: 맨 위 머리말(--- ... ---)이 없음")
        continue
    fm = load_yaml(path, m.group(1))
    body = m.group(2)
    if fm is None:
        continue
    if "date" in fm and not is_date(fm["date"]):
        errors.append(f"{rel(path)}: 날짜는 YYYY-MM-DD 형식이어야 함 — {fm['date']!r}")
    if "/news/" in rel(path) + "/" and not path.endswith("_index.md"):
        if "date" not in fm:
            errors.append(f"{rel(path)}: News에 날짜(date)가 없음")
        if not body.strip():
            errors.append(f"{rel(path)}: News 내용이 비어 있음")
    check_image(path, fm.get("image"), "목록 사진")
    for url in fm.get("photos", []) or []:
        check_image(path, url, "사진")
    for c in fm.get("carousel", []) or []:
        check_image(path, c.get("image"), "슬라이드 사진")
    for url in re.findall(r"""(?:src|href)=["'](/uploads/[^"']+)""", body) + re.findall(r"\]\((/uploads/[^)\s]+)", body):
        check_image(path, url)

# ---------- 사진 파일 이름 규칙 (경고만) ----------
UPLOADS = os.path.join(ROOT, "static", "uploads")
NAME_RULE = re.compile(r"(people|publications|gallery|research|slides|site)/[A-Za-z0-9._-]+")
for dp, _, fn in os.walk(UPLOADS):
    for f in fn:
        r = os.path.relpath(os.path.join(dp, f), UPLOADS).replace("\\", "/")
        if not NAME_RULE.fullmatch(r):
            warnings.append(f"static/uploads/{r}: 사진 이름이 규칙과 다름 — 폴더(people·publications·gallery·research·slides) 안에, "
                            "영문·숫자·`-`·`_`만 (예: people/Sihyun_Joo.jpg). README \"사진 파일 이름\" 참고")

# ---------- 결과 ----------
summary = os.environ.get("GITHUB_STEP_SUMMARY")
lines = []
if errors:
    lines.append(f"## ❌ 고칠 것 {len(errors)}건 (배포 멈춤)\n")
    lines += [f"- {e}" for e in errors]
if warnings:
    lines.append(f"\n## ⚠️ 확인 권장 {len(warnings)}건 (배포는 진행)\n")
    lines += [f"- {w}" for w in warnings]
if not errors and not warnings:
    lines.append("## ✅ 검사 통과")
out = "\n".join(lines)
print(out)
if summary:
    with open(summary, "a", encoding="utf-8") as f:
        f.write(out + "\n")
sys.exit(1 if errors else 0)
