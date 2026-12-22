#!/usr/bin/env python3
"""사진 파일 이름 통일 — 한 번만 실행한 기록 (2026-12-22).

WordPress에서 옮긴 사진은 `static/uploads/<연>/<월>/<아무 이름>`(한글·카톡 번호 등)이었다.
용도별 폴더 + 정해진 이름으로 바꾸고, data/·content/·layouts/ 안의 경로도 같이 고친다.

  people/        Members·PI 증명사진     <영문 이름, 띄어쓰기는 _>.jpg      예 people/Sihyun_Joo.jpg
  publications/  논문 대표 그림          <논문 데이터 파일 이름>.jpg        예 publications/2026-adfm-79687.jpg
  gallery/       Gallery 사진            <날짜>_<제목>-<번호>.jpg           예 gallery/2026-09-16_homecoming-event-with-alumni-01.jpg
                 (목록 썸네일로만 쓰는 사진은 -thumb)
  research/      Research 그림           <페이지 이름>-<번호>.png, 썸네일 <페이지 이름>-thumb.jpg
  slides/        Home 슬라이드           <순서>_<설명>.jpg                  예 slides/01_nt.jpg
  site/          로고 등 사이트 공통

확장자는 소문자로, .jpeg는 .jpg로 (파일 내용은 그대로). 결과 대응표: image_renames.csv

  python scripts/migrate/rename_images.py --dry-run   # 바꿀 목록만 출력
  python scripts/migrate/rename_images.py             # 실제로 바꿈
"""
import csv
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
DRY = "--dry-run" in sys.argv

REF = re.compile(r"/uploads/[^\s\"'()<>,]+")
SAFE = re.compile(r"^/uploads/(people|publications|gallery|research|slides|site)/[A-Za-z0-9._-]+$")
# 명단에 한글로만 적힌 사람의 파일 이름 (영문 표기)
ROMAN = {"주혜원": "Hyewon Joo"}
MONTHS = ("january february februrary march april may june july august september october "
          "november december jan feb mar apr jun jul aug sep sept oct nov dec").split()

mapping = {}


def ext(p):
    e = os.path.splitext(p)[1].lower()
    return ".jpg" if e == ".jpeg" else e


def add(old, new):
    if old in mapping and mapping[old] != new:
        sys.exit(f"한 사진에 이름이 두 개: {old} → {mapping[old]} / {new}")
    mapping[old] = new


def person(name):
    name = ROMAN.get(name, name)
    if not name.isascii():
        sys.exit(f"영문 표기가 필요한 이름: {name} (ROMAN에 추가)")
    return "_".join(name.replace(".", "").split())


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def event(title):
    words = [w for w in slug(title).split("-") if w not in MONTHS and not re.fullmatch(r"\d{4}", w)]
    return "-".join(words) or "photo"


def front_matter(path):
    text = open(path, encoding="utf-8").read()
    _, fm, body = text.split("---", 2)
    return yaml.safe_load(fm) or {}, body


def numbered(prefix, thumb, body_refs):
    """본문 사진은 나오는 순서대로 -01, -02 … / 목록 썸네일로만 쓰는 사진은 -thumb."""
    seen = []
    for r in body_refs:
        if r not in seen:
            seen.append(r)
    for i, r in enumerate(seen, 1):
        add(r, f"{prefix}-{i:02d}{ext(r)}")
    if thumb and thumb not in seen:
        add(thumb, f"{prefix}-thumb{ext(thumb)}")


# Members · PI
for g in yaml.safe_load(open("data/members.yaml", encoding="utf-8"))["groups"]:
    for p in g.get("people") or []:
        if p.get("photo"):
            add(p["photo"], f"/uploads/people/{person(p['name'])}{ext(p['photo'])}")
pi = yaml.safe_load(open("data/pi.yaml", encoding="utf-8"))
add(pi["photo"], f"/uploads/people/{person(pi['name'])}{ext(pi['photo'])}")

# 논문
for f in sorted(os.listdir("data/publications")):
    d = yaml.safe_load(open(f"data/publications/{f}", encoding="utf-8"))
    if d.get("image"):
        add(d["image"], f"/uploads/publications/{os.path.splitext(f)[0]}{ext(d['image'])}")

# Home 슬라이드
home, _ = front_matter("content/_index.md")
for i, s in enumerate(home.get("carousel") or [], 1):
    add(s["image"], f"/uploads/slides/{i:02d}_{slug(s.get('alt') or 'slide')}{ext(s['image'])}")

# Gallery
for f in sorted(os.listdir("content/gallery")):
    if f == "_index.md":
        continue
    fm, body = front_matter(f"content/gallery/{f}")
    date = str(fm["date"])[:10]
    refs = REF.findall(body) + list(fm.get("photos") or [])
    numbered(f"/uploads/gallery/{date}_{event(fm['title'])}", fm.get("image"), refs)

# Research
for f in sorted(os.listdir("content/research")):
    if f == "_index.md":
        continue
    fm, body = front_matter(f"content/research/{f}")
    numbered(f"/uploads/research/{os.path.splitext(f)[0]}", fm.get("image"), REF.findall(body))

# 로고
add("/uploads/2021/07/funnano-logo-new.png", "/uploads/site/funnano-logo.png")

# ---- 확인: 빠진 파일·겹치는 이름·규칙 위반이 없어야 한다
files = set()
for dp, _, fn in os.walk("static/uploads"):
    for f in fn:
        files.add("/" + os.path.relpath(os.path.join(dp, f), "static").replace("\\", "/"))
todo = {o: n for o, n in mapping.items() if o != n}
left = sorted(files - set(mapping) - set(mapping.values()))
if left:
    sys.exit("어디에 쓰이는지 모르는 파일:\n  " + "\n  ".join(left))
if len(set(mapping.values())) != len(mapping):
    sys.exit("새 이름이 겹침")
bad = [n for n in mapping.values() if not SAFE.match(n)]
if bad:
    sys.exit("규칙에 안 맞는 새 이름: " + ", ".join(bad))
missing = [o for o in todo if o not in files]
if missing:
    sys.exit("파일이 없음: " + ", ".join(missing))

print(f"사진 {len(mapping)}장, 바꿀 것 {len(todo)}장")
if DRY:
    for o, n in sorted(todo.items(), key=lambda x: x[1]):
        print(f"  {o}  →  {n}")
    sys.exit(0)

# ---- 파일 옮기기
for o, n in todo.items():
    src, dst = "static" + o, "static" + n
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.rename(src, dst)
for dp, dn, fn in os.walk("static/uploads", topdown=False):  # 빈 연/월 폴더 정리
    if not os.listdir(dp):
        os.rmdir(dp)

# ---- 경로 고치기
changed = 0
for base in ("data", "content", "layouts"):
    for dp, _, fn in os.walk(base):
        for f in fn:
            if not f.endswith((".yaml", ".yml", ".md", ".html")):
                continue
            p = os.path.join(dp, f)
            t = open(p, encoding="utf-8").read()
            t2 = REF.sub(lambda m: todo.get(m.group(0), m.group(0)), t)
            if t2 != t:
                open(p, "w", encoding="utf-8", newline="\n").write(t2)
                changed += 1
print(f"경로를 고친 파일 {changed}개")

with open("scripts/migrate/image_renames.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["old", "new"])
    for o, n in sorted(todo.items(), key=lambda x: x[1]):
        w.writerow([o, n])
print("대응표: scripts/migrate/image_renames.csv")
