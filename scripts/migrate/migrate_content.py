"""1회용: 기존 WordPress 내려받은 자료(RAW) → Hugo 사이트(SITE)의 데이터·콘텐츠·이미지.
사용: python -I migrate_content.py <RAW> <SITE>
RAW/parsed/pubs.json (parse_pubs.py)와 RAW/parsed/doi_resolved.json이 먼저 있어야 한다.
결과 요약은 RAW/parsed/migration_report.json 에 남긴다."""
import json, os, re, shutil, sys, unicodedata, urllib.parse
from collections import Counter, defaultdict
import yaml
from bs4 import BeautifulSoup, NavigableString, Tag

RAW, SITE = sys.argv[1], sys.argv[2]
HTML = os.path.join(RAW, "html")
UPLOAD_PREFIX = "https://funnano.kaist.ac.kr/wp-content/uploads/"
used_uploads = set()
report = defaultdict(list)


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").replace("\u2010", "-").replace("\u2011", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def soup_of(name):
    return BeautifulSoup(open(os.path.join(HTML, name), encoding="utf-8").read(), "html.parser")


def local(url):
    """wp-content/uploads URL → /uploads/... (and remember to copy the file)."""
    if not url:
        return url
    if url.startswith(UPLOAD_PREFIX):
        rel = urllib.parse.unquote(url[len(UPLOAD_PREFIX):])
        used_uploads.add(rel)
        return "/uploads/" + rel
    return url


OLD_TO_NEW = {
    "/": "/", "/index.php/2020-2/": "/publications/", "/index.php/2010-2019/": "/publications/2010-2019/",
    "/index.php/2007-2009/": "/publications/2007-2009/", "/index.php/2002-2006/": "/publications/2002-2006/",
    "/index.php/lab-news-2/": "/news/", "/index.php/principal-investigator/": "/principal-investigator/",
    "/index.php/members/": "/members/", "/index.php/alumni/": "/alumni/",
    "/index.php/category/gallery/": "/gallery/", "/index.php/category/research/": "/research/",
}
POST_NEW = {}   # 옛 글 주소 → 새 주소 (migrate_posts가 채운다)


def map_link(url):
    path = urllib.parse.urlparse(url).path
    if path in OLD_TO_NEW:
        return OLD_TO_NEW[path]
    if path in POST_NEW:
        return POST_NEW[path]
    report["links_unmapped"].append(url)
    return url


def rewrite_html(h):
    h = re.sub(r'\s(srcset|sizes|data-full-url|data-link|data-id|decoding|loading|fetchpriority|data-type)="[^"]*"', "", h)
    h = re.sub(r"https://funnano\.kaist\.ac\.kr/wp-content/uploads/[^\s\"'<>)]+", lambda m: local(m.group(0)), h)
    h = re.sub(r'href="(https://funnano\.kaist\.ac\.kr/[^"]*)"', lambda m: 'href="' + map_link(m.group(1)) + '"', h)
    h = re.sub(r"\s*wp-block-gallery-\d+", "", h)                 # 페이지마다 번호가 붙던 class (공통 규칙으로 대체)
    h = re.sub(r'\sclass="wp-image-\d+"', "", h)
    h = re.sub(r'(class="[^"]*?)\s*wp-image-\d+', r"\1", h)
    return h


def write_html(path, front, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("---\n")
        yaml.safe_dump(front, f, allow_unicode=True, sort_keys=False, width=1000)
        f.write("---\n")
        # 본문은 HTML 그대로 둔다. 빈 줄을 없애 Markdown이 한 덩어리 HTML로 통과시키게 한다.
        f.write(re.sub(r"\n\s*\n", "\n", body.strip()) + "\n")


def inline_md(el):
    """inline HTML → Markdown 비슷한 텍스트 (strong/em/a/br만 변환, sub/sup은 HTML 유지)."""
    out = []
    for ch in el.children:
        if isinstance(ch, NavigableString):
            out.append(str(ch))
        elif isinstance(ch, Tag):
            inner = inline_md(ch)
            if ch.name in ("strong", "b"):
                out.append(f"**{inner.strip()}**" + (" " if inner.endswith(" ") else "") if inner.strip() else inner)
            elif ch.name in ("em", "i"):
                out.append(f"*{inner.strip()}*" + (" " if inner.endswith(" ") else "") if inner.strip() else inner)
            elif ch.name == "a":
                out.append(f"[{inner.strip()}]({ch.get('href', '')})")
            elif ch.name == "br":
                out.append("\n")
            elif ch.name in ("sub", "sup"):
                out.append(f"<{ch.name}>{inner}</{ch.name}>")
            else:
                out.append(inner)
    return "".join(out)


def clean_md(s):
    s = unicodedata.normalize("NFKC", s).replace("\xa0", " ")
    s = re.sub(r"\*\*\s*\*\*", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    return "\n".join(line.strip() for line in s.split("\n")).strip()


def dump_yaml(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, width=1000)


def news_title(body):
    """CMS 목록에서 알아보기 위한 제목 (사이트 화면에는 안 나옴)."""
    t = re.sub(r"<[^>]+>", "", body)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = " ".join(re.sub(r"[*_`]", "", t).split())
    return t if len(t) <= 70 else t[:67].rstrip() + "…"


def write_md(path, front, body=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("---\n")
        yaml.safe_dump(front, f, allow_unicode=True, sort_keys=False, width=1000)
        f.write("---\n")
        if body:
            f.write(body.rstrip() + "\n")


# ---------------------------------------------------------------- people
def parse_members():
    soup = soup_of("page-members.html")
    groups, cur = [], None
    for k in soup.select_one(".nv-content-wrap").find_all(recursive=False):
        if k.name == "p" and norm(k.get_text()):
            cur = {"title": norm(k.get_text()), "people": []}
            groups.append(cur)
        elif "wp-block-columns" in (k.get("class") or []) and cur is not None:
            img = k.find("img")
            name_p = k.find("p", class_="has-medium-font-size")
            ps = [p for p in k.find_all("p") if p is not name_p]
            person = {"name": norm(name_p.get_text()) if name_p else ""}
            emails = [norm(p.get_text()) for p in ps if "[at]" in p.get_text()]
            if emails:
                person["email"] = emails[0]
            inner = k.find_all("div", class_="wp-block-columns")
            if inner:
                cols = inner[-1].find_all("div", class_="wp-block-column", recursive=False)
                periods = [norm(x) for x in inline_md(cols[0]).replace("*", "").split("\n") if norm(x)]
                roles = [norm(x) for x in inline_md(cols[1]).split("\n") if norm(x)] if len(cols) > 1 else []
                person["history"] = [{"period": p, "role": r} for p, r in zip(periods, roles)]
                if len(periods) != len(roles):
                    report["members_history_mismatch"].append(person["name"])
            if img:
                person["photo"] = local(img.get("src"))
                hm = re.search(r"height:\s*(\d+)px", img.get("style") or "")
                if hm and hm.group(1) != "224":
                    person["photo_height"] = int(hm.group(1))
            cur["people"].append(person)
    return groups


def parse_alumni():
    soup = soup_of("page-alumni.html")
    groups, cur, gap = [], None, None
    for k in soup.select_one(".nv-content-wrap").find_all(recursive=False):
        if "wp-block-spacer" in (k.get("class") or []):
            hm = re.search(r"height:(\d+)px", k.get("style") or "")
            gap = int(hm.group(1)) if hm else None
        elif k.name == "p" and norm(k.get_text()):
            cur = {"title": norm(k.get_text()), "space_before": gap or 0, "people": []}
            groups.append(cur)
            gap = None
        elif "wp-block-columns" in (k.get("class") or []) and cur is not None:
            cols = k.find_all("div", class_="wp-block-column", recursive=False)
            label = norm(cols[0].get_text())
            m = re.match(r"^(\d+)\.\s*(.+)$", label)
            num, name = (int(m.group(1)), m.group(2)) if m else (None, label)
            lines = [clean_md(x) for x in inline_md(cols[1]).split("\n") if norm(x)] if len(cols) > 1 else []
            cur["people"].append({"name": name, "no": num, "lines": lines})
    # 번호가 "목록 길이부터 1까지"와 같으면 번호는 자동 계산(저장 안 함)
    for g in groups:
        n = len(g["people"])
        if [p["no"] for p in g["people"]] == list(range(n, 0, -1)):
            for p in g["people"]:
                p.pop("no")
        else:
            report["alumni_numbering_kept"].append(g["title"])
    return groups


def parse_pi():
    soup = soup_of("page-principal-investigator.html")
    blocks = soup.select_one(".nv-content-wrap").find_all("div", class_="wp-block-columns", recursive=False)
    top, detail = blocks[0], blocks[1]
    img = top.find("img")
    right = top.find_all("div", class_="wp-block-column", recursive=False)[1]
    ps = right.find_all("p", recursive=False)
    pi = {"name": norm(ps[0].get_text()), "photo": local(img.get("src")),
          "positions": clean_md(inline_md(ps[1])), "contact": clean_md(inline_md(ps[2]))}
    a = right.find("a")
    if a:
        pi["scholar_url"] = a.get("href")
        pi["scholar_label"] = norm(a.get_text())
    sections, cur = [], None
    dcol = detail.find_all("div", class_="wp-block-column", recursive=False)[1]
    for p in dcol.find_all("p", recursive=False):
        style = p.get("style") or ""
        txt = norm(p.get_text())
        if not txt:
            continue
        if "font-size:14px" not in style and p.find("strong") and norm(p.find("strong").get_text()) == txt:
            cur = {"heading": txt, "items": []}
            sections.append(cur)
        elif cur is not None:
            cur["items"].append(clean_md(inline_md(p)))
    pi["sections"] = sections
    return pi


# ---------------------------------------------------------------- news
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def parse_news(site):
    soup = soup_of("page-lab-news-2.html")
    paras = [p for p in soup.select_one(".nv-content-wrap").find_all("p", recursive=False) if norm(p.get_text())]
    count = 0
    per_month = Counter()
    for idx, p in enumerate(paras):
        plain = norm(p.get_text())
        m = re.match(r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\s*[–\-—]\s*(.+)$", plain)
        if not m:
            report["news_unparsed"].append(plain[:80])
            continue
        month = MONTHS.index(m.group(1)) + 1
        year = int(m.group(2))
        md = clean_md(inline_md(p))
        dm = re.search(r"[–—]|\s-\s", md[:60])
        text = md[dm.end():] if dm else m.group(3)
        text = re.sub(r"^[\s*]+", "", text).strip()
        if text.count("**") % 2:
            text = text.replace("**", "", 1)
        if text.count("*") % 2:
            text = text.replace("*", "", 1)
        key = f"{year}-{month:02d}"
        slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[*\[\]()]", "", m.group(3).lower()))[:40].strip("-")
        path = os.path.join(site, "content", "news", f"{key}-{len(paras) - idx:03d}-{slug}.md")
        write_md(path, {"title": news_title(text), "date": f"{key}-01", "weight": idx + 1}, text)
        count += 1
    return count


# ---------------------------------------------------------------- posts (research, gallery)
def load_rest(t):
    out = []
    for f in sorted(os.listdir(os.path.join(RAW, "rest"))):
        if f.startswith(t + "_p"):
            out += json.load(open(os.path.join(RAW, "rest", f), encoding="utf-8"))
    return out


def post_body(slug, fix):
    soup = soup_of(f"post-{slug}.html")
    ec = soup.select_one(".nv-content-wrap")
    h = "".join(str(c) for c in ec.contents).strip()
    for bad, good in fix.items():
        h = h.replace(bad, good)
    return h


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower().replace("&", " ")).strip("-")


def migrate_posts(site):
    posts = load_rest("posts")
    cats = {c["id"]: c["slug"] for c in load_rest("categories")}
    counts = Counter()
    listing = {}   # 목록 화면의 썸네일·요약문을 그대로 쓴다
    for f in sorted(os.listdir(HTML)):
        if f.startswith("category-"):
            for art in soup_of(f).find_all("article"):
                a = art.find("a", href=True)
                img = art.find("img")
                ex = art.select_one(".excerpt-wrap p")
                if ex is not None:
                    for x in ex.find_all("a"):
                        x.decompose()
                listing[a["href"]] = {"thumb": img.get("src") if img else None, "summary": norm(ex.get_text()) if ex else None}
    items = []
    for p in posts:
        cat = [cats[c] for c in p["categories"]][0]
        title = norm(BeautifulSoup(p["title"]["rendered"], "html.parser").get_text())
        slug = slugify(title) if cat == "research" else p["slug"]
        old_path = urllib.parse.urlparse(p["link"]).path
        POST_NEW[old_path] = f"/{cat}/{slug}/"
        items.append((p, cat, title, slug, old_path))
    for p, cat, title, slug, old_path in items:
        li = listing.get(p["link"], {})
        thumb = li.get("thumb")
        front = {"title": title, "date": p["date"][:10]}
        if thumb:
            front["image"] = local(thumb)
        if li.get("summary"):
            front["excerpt"] = li["summary"]
        front["aliases"] = [old_path]
        body = post_body(p["slug"], {})
        body = rewrite_html(body)
        # 기존 사이트에서 이미 깨져 있던 본문 사진(서버에 파일 없음) → 같은 글의 목록 썸네일 원본으로 대체
        for m in re.findall(r'src="(/uploads/[^"]+)"', body):
            rel = m[len("/uploads/"):]
            if not os.path.exists(os.path.join(RAW, "wp-content", "uploads", rel)) and front.get("image"):
                body = body.replace(m, front["image"])
                used_uploads.discard(rel)
                report["broken_image_replaced"].append({"post": title, "missing": m, "replacement": front["image"]})
        write_html(os.path.join(site, "content", cat, f"{slug}.md"), front, body)
        counts[cat] += 1
    return counts


# ---------------------------------------------------------------- home
def migrate_home(site):
    soup = soup_of("page-home.html")
    kids = soup.select_one(".nv-content-wrap").find_all(recursive=False)
    slides = []
    for it in kids[1].select(".wpcp-single-item"):
        img = it.find("img")
        slides.append({"image": local(img.get("src")), "alt": img.get("alt", ""),
                       "width": int(img.get("width")), "height": int(img.get("height"))})
    body = "\n".join(rewrite_html(str(b)) for b in kids[2:13])   # 소개·연락·모집 공고 (그대로)
    write_html(os.path.join(site, "content", "_index.md"),
               {"title": "Funnano Lab.", "carousel": slides, "recent_publications": 5, "recent_news": 5}, body)
    return len(slides)


def write_pages(site):
    """데이터로 그리는 페이지들의 껍데기(제목·주소·옛 주소)."""
    pages = [
        ("publications/_index.md", {"title": "2020 –", "layout": "publications", "spacer_top": 0,  "year_from": 2020, "year_to": 9999,
                                     "separator": "has-alpha-channel-opacity", "aliases": ["/index.php/2020-2/"]}),
        ("publications/2010-2019.md", {"title": "2010 – 2019", "layout": "publications", "spacer_top": 120,  "year_from": 2010, "year_to": 2019,
                                       "separator": "is-style-wide", "aliases": ["/index.php/2010-2019/"]}),
        ("publications/2007-2009.md", {"title": "2007 – 2009", "layout": "publications", "spacer_top": 120,  "year_from": 2007, "year_to": 2009,
                                       "separator": "is-style-wide", "aliases": ["/index.php/2007-2009/"]}),
        ("publications/2002-2006.md", {"title": "2002 – 2006", "layout": "publications", "spacer_top": 120,  "year_from": 2002, "year_to": 2006,
                                       "separator": "is-style-wide", "aliases": ["/index.php/2002-2006/"]}),
        ("principal-investigator.md", {"title": "Principal Investigator", "layout": "pi", "hide_title": True, "aliases": ["/index.php/principal-investigator/"]}),
        ("members.md", {"title": "Members", "layout": "members", "container": "container-fluid", "aliases": ["/index.php/members/"]}),
        ("alumni.md", {"title": "Alumni", "layout": "alumni", "aliases": ["/index.php/alumni/"]}),
        ("news/_index.md", {"title": "News", "aliases": ["/index.php/lab-news-2/"],
                            "cascade": [{"build": {"render": "never", "list": "local"}, "target": {"kind": "page"}}]}),
        ("gallery/_index.md", {"title": "Gallery", "aliases": ["/index.php/category/gallery/", "/index.php/category/gallery/page/2/",
                                                               "/index.php/category/gallery/page/3/"]}),
        ("research/_index.md", {"title": "Research", "aliases": ["/index.php/category/research/"]}),
    ]
    for rel, front in pages:
        write_md(os.path.join(site, "content", rel), front)


# ---------------------------------------------------------------- publications
def file_key(year, doi, title):
    if doi:
        tail = re.sub(r"[^a-z0-9]+", "-", doi.split("/", 1)[1].lower()).strip("-")
    else:
        tail = "-".join(re.findall(r"[a-z0-9]+", title.lower())[:6])
    return f"{year}-{tail}"[:80]


def name_core(n):
    return re.sub(r"[†‡*#\s]+", " ", n).strip()


def equal_names(line):
    m = re.match(r"^(.*?)\s+contributed to (?:this|the) work equally\.?$", line.strip(), re.I)
    if not m:
        return None
    return [x.strip() for x in re.split(r",\s*and\s+|,\s*|\s+and\s+", m.group(1)) if x.strip()]


def migrate_pubs(site, roster):
    recs = json.load(open(os.path.join(RAW, "parsed", "pubs.json"), encoding="utf-8"))
    cr = json.load(open(os.path.join(RAW, "parsed", "crossref_check.json"), encoding="utf-8"))
    roster_set = set(roster)
    stats = Counter()
    # pass 1: 명단에 없는데 굵게 표시된 이름 빈도
    extra = Counter()
    for r in recs:
        for t in r["author_tokens"]:
            if t["bold"] and t["core"] not in roster_set:
                extra[t["core"]] += 1
    aliases = sorted(n for n, c in extra.items() if c >= 2)
    expected_set = roster_set | set(aliases)
    out, used = [], set()
    for r in recs:
        c = cr[str(r["seq"])]
        doi = r.get("doi")
        if doi and c.get("ratio", 0) >= 0.9:
            pass
        elif c.get("search"):
            if doi:
                report["pubs_doi_corrected"].append({"title": r["title"][:70], "site_link": r["url"], "doi": c["search"]["doi"]})
            else:
                report["pubs_doi_found"].append({"title": r["title"][:70], "site_link": r["url"], "doi": c["search"]["doi"]})
            doi = c["search"]["doi"]
        elif doi:
            report["pubs_doi_unverified"].append({"title": r["title"][:70], "doi": doi})
        rec = {"title": r["title_html"] if re.search(r"<(sub|sup|em|i)\b", r["title_html"]) else r["title"],
               "journal": r["journal"]}
        date = r.get("date")
        if not date:
            dp = (c.get("date_parts") or (c.get("search") or {}).get("date_parts"))
            if dp:
                date = f"{dp[0]:04d}-{(dp[1] if len(dp) > 1 else 1):02d}-{(dp[2] if len(dp) > 2 else 1):02d}"
                report["pubs_date_from_crossref"].append({"title": r["title"][:60], "date": date})
        rec["date"] = date
        if not r.get("citation_is_date") and r.get("citation"):
            rec["citation"] = r["citation"]
        rec["authors"] = r["authors"]
        if r["authors"] != r["authors_source"]:
            stats["authors_normalized"] += 1
        if doi:
            rec["doi"] = doi
        elif r.get("url"):
            rec["url"] = r["url"]
        else:
            report["pubs_no_link"].append(r["title"][:60])
        # 굵게 예외
        bx, bs = [], []
        for t in r["author_tokens"]:
            exp = t["core"] in expected_set
            if t["bold"] and not exp:
                bx.append(t["core"])
            elif exp and not t["bold"]:
                bs.append(t["core"])
        if bx:
            rec["bold_extra"] = sorted(set(bx))
        if bs:
            # 기존 화면에서 연구실 사람인데 굵게가 빠진 경우 → 규칙 2(D11)대로 굵게 한다 (보고서에 목록)
            report["pubs_bold_rule_applied"].append({"title": r["title"][:70], "names": sorted(set(bs))})
        # 하단 문구: 공동1저자 문구는 † 이름으로 자동 생성 (D11). 이름이 같으면 저장하지 않는다.
        daggers = [name_core(t["name"]) for t in r["author_tokens"] if "†" in t["name"]]
        notes, eq_override = [], None
        for line in r["note_lines"]:
            names = equal_names(line)
            if names is None:
                notes.append(line)
            elif len(daggers) >= 2 and sorted(names) == sorted(daggers):
                stats["equal_note_auto"] += 1
            else:
                eq_override = line
                report["pubs_equal_note_kept"].append({"title": r["title"][:60], "note": line, "daggers": daggers})
        if eq_override:
            rec["equal_note"] = eq_override
        elif len(daggers) >= 2 and not any(equal_names(x) for x in r["note_lines"]):
            report["pubs_equal_note_added"].append(r["title"][:60])
        if notes:
            rec["note"] = "\n".join(notes)
        # 그림
        if r.get("image_src"):
            rec["image"] = local(r["image_src"])
            # 화면에 보이는 크기: 스타일(크기 조정) > width/height 속성 (WordPress가 표시 크기를 이 값으로 고정했다)
            st = r.get("image_style") or ""
            wm = re.search(r"width:\s*(\d+)px", st)
            aw = (r.get("image_wh") or [None, None])[0]
            if wm:
                rec["image_width"] = int(wm.group(1))
            elif aw and str(aw).isdigit():
                rec["image_width"] = int(aw)
        else:
            report["pubs_no_image"].append(r["title"][:60])
        rec["seq"] = r["seq"]
        key = file_key((date or "0000")[:4], doi, r["title"])
        while key in used:
            key += "-b"
        used.add(key)
        out.append((key, rec))
    # 연도만 알던 옛 논문: 정렬용 날짜를 원래 목록 순서가 유지되도록 정한다 (화면에는 citation이 보임)
    prec = {r["seq"]: r.get("date_precision") for r in recs}
    above = None
    for key, rec in out:   # out은 원래 화면 순서(최신 → 과거)
        if prec.get(rec["seq"]) == "year" and rec.get("date"):
            y = rec["date"][:4]
            rec["date"] = above if (above and above[:4] == y) else f"{y}-12-31"
            stats["sort_date_assigned"] += 1
        above = rec["date"]
    for key, rec in out:
        dump_yaml(os.path.join(site, "data", "publications", key + ".yaml"), rec)
    dump_yaml(os.path.join(site, "data", "bold_names.yaml"),
              {"names": aliases})
    return len(out), stats, aliases, sorted(n for n, c in extra.items() if c < 2)


def main():
    for sub in ("data/publications", "content", "static/uploads"):
        shutil.rmtree(os.path.join(SITE, sub), ignore_errors=True)
    members = parse_members()
    alumni = parse_alumni()
    pi = parse_pi()
    dump_yaml(os.path.join(SITE, "data", "members.yaml"), {"groups": members})
    dump_yaml(os.path.join(SITE, "data", "alumni.yaml"), {"groups": alumni})
    dump_yaml(os.path.join(SITE, "data", "pi.yaml"), pi)
    roster = [pi["name"]] + [p["name"] for g in members for p in g["people"]] + [p["name"] for g in alumni for p in g["people"]]
    roster = [norm(n) for n in roster]
    n_pubs, stats, aliases, single = migrate_pubs(SITE, roster)
    n_news = parse_news(SITE)
    post_counts = migrate_posts(SITE)
    n_slides = migrate_home(SITE)
    write_pages(SITE)
    used_uploads.add("2021/07/funnano-logo-new.png")   # 머리글 로고 (build_theme.py가 header에 넣음)
    # images
    copied, missing = 0, []
    for rel in sorted(used_uploads):
        src = os.path.join(RAW, "wp-content", "uploads", rel)
        dst = os.path.join(SITE, "static", "uploads", rel)
        if os.path.exists(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            copied += 1
        else:
            missing.append(rel)
    summary = {"publications": n_pubs, "pub_stats": dict(stats), "bold_alias_names": aliases,
               "bold_extra_single": single,
               "members": {g["title"]: len(g["people"]) for g in members},
               "alumni": {g["title"]: len(g["people"]) for g in alumni},
               "pi_sections": [s["heading"] for s in pi["sections"]],
               "news": n_news, "posts": dict(post_counts), "carousel": n_slides,
               "images_copied": copied, "images_missing": missing, **{k: v for k, v in report.items()}}
    json.dump(summary, open(os.path.join(RAW, "parsed", "migration_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1)[:6000])


sys.stdout.reconfigure(encoding="utf-8")
main()
