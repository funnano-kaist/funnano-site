"""1회용 검증: 기존 Publications 화면과 새 사이트 화면을 논문 단위로 비교한다.
사용: python -I compare_pubs.py <RAW> <PUBLIC> <OUT.json>"""
import json, os, re, sys, unicodedata
from bs4 import BeautifulSoup
RAW, PUB, OUT = sys.argv[1:4]
sys.stdout.reconfigure(encoding="utf-8")
def norm(s):
    s = unicodedata.normalize("NFKC", s or "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()
def core(n): return re.sub(r"[†‡*#+\s,]+", " ", n).strip()
def entries(path):
    s = BeautifulSoup(open(path, encoding="utf-8").read(), "html.parser")
    out = []
    for tp in s.select(".nv-content-wrap p.has-medium-font-size"):
        col = tp.find_parent("div", class_="wp-block-column")
        ps = [p for p in col.find_all("p") if p is not tp and norm(p.get_text())]
        bold = set()
        for p in ps[:2]:
            for b in p.find_all(["strong", "b"]):
                if b.find_parent("em") or b.find("em"):   # 저널명
                    continue
                for n in re.split(r",| and ", b.get_text()):
                    c = core(n)
                    if len(c) >= 3: bold.add(c)
        a = col.find("a", string=re.compile(r"Link"))
        img = col.find_parent("div", class_="wp-block-columns").find("img")
        out.append({"title": norm(tp.get_text()), "bold": bold, "link": a["href"] if a else None,
                    "img": os.path.basename(img["src"]) if img else None,
                    "text": norm(" ".join(p.get_text(" ") for p in ps))})
    return out
pairs = [("page-2020-2.html", "publications/index.html"), ("page-2010-2019.html", "publications/2010-2019/index.html"),
         ("page-2007-2009.html", "publications/2007-2009/index.html"), ("page-2002-2006.html", "publications/2002-2006/index.html")]
rep = {"pages": [], "bold_diff": [], "order_diff": [], "img_diff": [], "missing": []}
for old, new in pairs:
    o = entries(os.path.join(RAW, "html", old)); n = entries(os.path.join(PUB, new))
    rep["pages"].append({"page": old, "old": len(o), "new": len(n)})
    nt = {e["title"]: e for e in n}
    if [e["title"] for e in o] != [e["title"] for e in n]:
        mism = [(i, a["title"][:50], b["title"][:50]) for i, (a, b) in enumerate(zip(o, n)) if a["title"] != b["title"]]
        rep["order_diff"].append({"page": old, "first_mismatches": mism[:5], "count": len(mism)})
    for e in o:
        m = nt.get(e["title"])
        if not m:
            rep["missing"].append(e["title"]); continue
        if e["bold"] != m["bold"]:
            rep["bold_diff"].append({"title": e["title"][:60], "only_old": sorted(e["bold"] - m["bold"]), "only_new": sorted(m["bold"] - e["bold"])})
        if e["img"] != m["img"]:
            rep["img_diff"].append({"title": e["title"][:60], "old": e["img"], "new": m["img"]})
json.dump(rep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)
print("pages:", rep["pages"]); print("missing:", len(rep["missing"]), "order_diff:", rep["order_diff"])
print("bold_diff:", len(rep["bold_diff"])); [print("  ", x) for x in rep["bold_diff"][:25]]
print("img_diff:", len(rep["img_diff"]), rep["img_diff"][:5])
