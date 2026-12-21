"""1회용: 기존 Publications 4개 페이지 HTML → 논문 레코드(JSON).
사용: python -I parse_pubs.py <RAW> <OUT.json>
레코드마다 원래 화면의 제목·저널·서지·저자(굵게 여부)·링크·그림·하단 문구를 담는다."""
import json, os, re, sys, unicodedata
from bs4 import BeautifulSoup, NavigableString, Tag

RAW, OUT = sys.argv[1], sys.argv[2]
PAGES = [("page-2020-2.html", "2020-present"), ("page-2010-2019.html", "2010-2019"),
         ("page-2007-2009.html", "2007-2009"), ("page-2002-2006.html", "2002-2006")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
# 원본 저자 목록의 명백한 오타 (이름 중간에 쉼표) — 보고서에 남긴다
AUTHOR_TYPOS = {"Hyeong Jun, Kim": "Hyeong Jun Kim", "Jong Chan, Kim": "Jong Chan Kim"}


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").replace("\u2010", "-").replace("\u2011", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def doi_from(url):
    u = urllib_unquote(url.strip())
    m = re.search(r"doi\.org/(10\.\d{4,9}/[^\s?#]+)", u, re.I)
    if m:
        return m.group(1).rstrip("/")
    m = re.search(r"/doi/(?:full/|abs/|pdf/|epdf/|pdfdirect/)?(10\.\d{4,9}/[^?#]+)", u)
    if m:
        d = m.group(1)
        if "/article/doi/" in u:
            d = "/".join(d.split("/")[:2])
        return d.rstrip("/")
    m = re.search(r"(?:iopscience\.iop\.org|link\.springer\.com)/article/(10\.\d{4,9}/[^?#]+)", u)
    if m:
        return m.group(1).rstrip("/")
    m = re.search(r"nature\.com/articles/([a-z0-9.\-]+)$", u.split("?")[0])
    if m:
        return "10.1038/" + m.group(1)
    return None


def urllib_unquote(s):
    import urllib.parse
    return urllib.parse.unquote(s)


def text_mask(el):
    """(text, mask): mask[i] is True when char i sits inside <strong>/<b>; <br> → '\n'."""
    out = []

    def walk(node, bold):
        for ch in node.children:
            if isinstance(ch, NavigableString):
                out.extend((c, bold) for c in str(ch))
            elif isinstance(ch, Tag):
                if ch.name == "br":
                    out.append(("\n", bold))
                elif ch.name == "a":
                    continue
                else:
                    walk(ch, bold or ch.name in ("strong", "b"))
    walk(el, False)
    return "".join(c for c, _ in out), [b for _, b in out]


def bold_runs(text, mask):
    runs, cur = [], []
    for c, b in zip(text, mask):
        if b:
            cur.append(c)
        elif cur:
            runs.append(norm("".join(cur)))
            cur = []
    if cur:
        runs.append(norm("".join(cur)))
    return [r for r in runs if r]


def clean_authors(a):
    a = norm(a)
    for bad, good in AUTHOR_TYPOS.items():
        a = a.replace(bad, good)
    a = re.sub(r"\s*\[\s*(Link\s*\]?)?\s*$", "", a)
    a = re.sub(r"(?<=[A-Za-z.])\s?\+", "†", a)           # 옛 공동1저자 표시 '+' → '†' (D11 규칙 1)
    a = re.sub(r",\s*([†‡*]+)", r"\1,", a)                # 'Park,†' → 'Park†,'
    a = re.sub(r"\s+&\s+", " and ", a)
    a = re.sub(r",(?=\S)", ", ", a)
    return re.sub(r"\s+", " ", a).strip().rstrip(",").strip()


def split_names(a):
    return [p.strip() for p in re.split(r", and |, |(?<=\S) and ", a) if p.strip()]


def core(name):
    return re.sub(r"[†‡*#\s]+", " ", name).strip()


def main():
    recs, seq = [], 100000
    for fname, page in PAGES:
        soup = BeautifulSoup(open(os.path.join(RAW, "html", fname), encoding="utf-8").read(), "html.parser")
        ec = soup.select_one(".nv-content-wrap")
        blocks = []
        for tp in ec.select("p.has-medium-font-size"):
            b = tp.find_parent("div", class_="wp-block-columns")
            if b is not None and b not in blocks:
                blocks.append(b)
        for blk in blocks:
            cols = blk.find_all("div", class_="wp-block-column", recursive=False)
            left = cols[0]
            right = next((c for c in cols[1:] if c.find("img")), cols[1] if len(cols) > 1 else None)   # 그림 칸 (가끔 빈 칸이 끼어 있음)
            title_p = left.find("p", class_="has-medium-font-size")
            others = [p for p in left.find_all("p") if p is not title_p and norm(p.get_text())]
            if not others:
                print("SKIP", fname, norm(title_p.get_text())[:60])
                continue
            rec = {"page": page, "title": norm(title_p.get_text()),
                   "title_html": norm("".join(str(c) for c in title_p.contents))}
            # 링크
            a = left.find("a", string=re.compile(r"\[\s*Link\s*\]", re.I)) or left.find("a", href=True)
            rec["url"] = a["href"].strip() if a else None
            rec["doi"] = doi_from(rec["url"]) if rec["url"] else None
            # 서지 줄 / 저자 줄
            info = others[0]
            t, m = text_mask(info)
            if "\n" in t.strip("\n"):
                cut = t.index("\n", len(t) - len(t.lstrip("\n")))
                head, auth_t, auth_m = t[:cut], t[cut + 1:], m[cut + 1:]
                notes_p = others[1:]
            else:
                head = t
                auth_t, auth_m = text_mask(others[1]) if len(others) > 1 else ("", [])
                notes_p = others[2:]
                rec["split_paragraphs"] = True
            j = info.find("strong") or info.find("em")
            rec["journal"] = norm(j.get_text()).rstrip(", ").strip() if j else ""
            hn = norm(head)
            cite = hn[len(rec["journal"]):].lstrip(" ,").strip() if hn.startswith(rec["journal"]) else hn
            rec["citation"] = cite
            mm = re.fullmatch(r"(\d{1,2}) ([A-Z][a-z]+),? (\d{4})", cite)
            if mm and mm.group(2) in MONTHS:
                rec["date"] = f"{mm.group(3)}-{MONTHS.index(mm.group(2)) + 1:02d}-{int(mm.group(1)):02d}"
                rec["date_precision"] = "day"
                rec["citation_is_date"] = True
            else:
                rec["citation_is_date"] = False
                mm = re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}),? (\d{4})", cite) \
                    or None
                md = re.search(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December),? (\d{4})", cite)
                if mm:
                    rec["date"] = f"{mm.group(3)}-{MONTHS.index(mm.group(1)) + 1:02d}-{int(mm.group(2)):02d}"
                    rec["date_precision"] = "day"
                elif md:
                    rec["date"] = f"{md.group(3)}-{MONTHS.index(md.group(2)) + 1:02d}-{int(md.group(1)):02d}"
                    rec["date_precision"] = "day"
                else:
                    y = re.search(r"\b(19|20)\d{2}\b", cite)
                    rec["date"] = f"{y.group(0)}-01-01" if y else None
                    rec["date_precision"] = "year" if y else None
            # 저자
            runs = bold_runs(auth_t, auth_m)
            authors = clean_authors(auth_t.replace("\n", " "))
            rec["authors_source"] = norm(auth_t.replace("\n", " "))
            rec["authors"] = authors
            toks = []
            for name in split_names(authors):
                c = core(name)
                bold = len(c) >= 3 and any(c in core(r.replace("+", "")) for r in runs)
                toks.append({"name": name, "core": c, "bold": bold})
            rec["author_tokens"] = toks
            # 하단 문구 (공동1저자 문구 / 표지 선정 등) — 줄 단위
            lines = []
            for p in notes_p:
                tt, _ = text_mask(p)
                for line in re.split(r"\n|(?<=\.)\s+(?=\*)|(?<=cover)\s+(?=[A-Z])", tt):
                    if norm(line):
                        lines.append(norm(line))
            rec["note_lines"] = lines
            # 그림
            img = right.find("img") if right else None
            if img:
                rec["image_src"] = img.get("src")
                rec["image_kind"] = "gallery" if right.find("figure", class_="wp-block-gallery") else "center"
                rec["image_wh"] = [img.get("width"), img.get("height")]
                rec["image_style"] = img.get("style")
            else:
                rec["image_src"] = None
            rec["seq"] = seq
            seq -= 1
            recs.append(rec)
    json.dump(recs, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("records:", len(recs))


main()
