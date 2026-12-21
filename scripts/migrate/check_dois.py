"""1회용: 논문 레코드의 DOI를 Crossref로 확인 (제목 일치 여부, 발행일). DOI가 없으면 제목으로 찾는다.
사용: python -I check_dois.py <pubs.json> <OUT.json>"""
import json, re, sys, time, unicodedata, urllib.parse, urllib.request, difflib
src, out_path = sys.argv[1], sys.argv[2]
sys.stdout.reconfigure(encoding="utf-8")
UA = {"User-Agent": "lab-site-migration/1.0"}
def n(s): return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", re.sub(r"<[^>]+>", "", s or "")).lower())
def get(url):
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return None
def dparts(it):
    for k in ("published-print", "published-online", "issued"):
        p = (it.get(k) or {}).get("date-parts", [[None]])[0]
        if p and p[0]: return k, p
    return None, None
recs = json.load(open(src, encoding="utf-8"))
try: out = json.load(open(out_path, encoding="utf-8"))
except Exception: out = {}
for r in recs:
    key = str(r["seq"])
    if key in out: continue
    res = {"title": r["title"]}
    if r.get("doi"):
        d = get("https://api.crossref.org/works/" + urllib.parse.quote(r["doi"]))
        it = d["message"] if d else None
        if it:
            ct = (it.get("title") or [""])[0]
            res.update(doi=r["doi"], cr_title=ct, ratio=round(difflib.SequenceMatcher(None, n(ct), n(r["title"])).ratio(), 3),
                       cr_journal=(it.get("container-title") or [""])[0])
            res["date_kind"], res["date_parts"] = dparts(it)
            on = (it.get("published-online") or {}).get("date-parts", [[None]])[0]
            res["online"] = on
        else:
            res.update(doi=r["doi"], cr_title=None, ratio=0)
    if not r.get("doi") or res.get("ratio", 0) < 0.9:
        q = urllib.parse.quote(r["title"][:250])
        d = get(f"https://api.crossref.org/works?query.bibliographic={q}&rows=5&select=DOI,title,container-title,issued,published-print,published-online,type")
        best = None
        for it in (d or {}).get("message", {}).get("items", []):
            ratio = difflib.SequenceMatcher(None, n((it.get("title") or [""])[0]), n(r["title"])).ratio()
            if it.get("type") in ("posted-content",) or it["DOI"].startswith("10.2139/") or re.search(r"\.s\d{3}$", it["DOI"]): continue
            if ratio > 0.93 and (best is None or ratio > best[0]): best = (ratio, it)
        if best:
            it = best[1]
            res["search"] = {"doi": it["DOI"], "ratio": round(best[0], 3), "journal": (it.get("container-title") or [""])[0]}
            res["search"]["date_kind"], res["search"]["date_parts"] = dparts(it)
    out[key] = res
    flag = "OK " if res.get("ratio", 0) >= 0.9 else ("FIX" if res.get("search") else "-- ")
    print(flag, r["page"], (r.get("doi") or "-"), "->", (res.get("search") or {}).get("doi", ""), "|", r["title"][:50])
    time.sleep(0.25)
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done", len(out))
