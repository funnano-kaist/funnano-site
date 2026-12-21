"""1회용: 기존 WordPress 사이트(funnano.kaist.ac.kr)의 공개 화면·CSS·이미지를 내려받는다.
인증서가 만료된 상태라 검증을 끄고 읽기만 한다 (내용 수집용, 인증서 증빙 아님).
사용: python -I fetch_wp.py <RAW 폴더>  (RAW/rest/*.json 이 먼저 있어야 함)"""
import json, glob, os, re, ssl, sys, time, urllib.request, urllib.parse
RAW = sys.argv[1]
BASE = "https://funnano.kaist.ac.kr"
CTX = ssl._create_unverified_context()
def get(url):
    parts = urllib.parse.urlsplit(url)
    url = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(urllib.parse.unquote(parts.path))))
    req = urllib.request.Request(url, headers={"User-Agent": "funnano-migration/1.0"})
    with urllib.request.urlopen(req, context=CTX, timeout=60) as r:
        return r.read()
def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)
def load(t):
    out = []
    for f in sorted(glob.glob(os.path.join(RAW, "rest", f"{t}_p*.json"))):
        out += json.load(open(f, encoding="utf-8"))
    return out
pages, posts, media = load("pages"), load("posts"), load("media")
urls = {BASE + "/": "home"}
for p in pages + posts:
    urls[p["link"]] = ("post-" if p in posts else "page-") + p["slug"]
for c in ("gallery", "research"):
    urls[f"{BASE}/index.php/category/{c}/"] = f"category-{c}"
html_all = ""
for u, name in urls.items():
    data = get(u); save(os.path.join(RAW, "html", name + ".html"), data)
    html_all += data.decode("utf-8", "replace")
print("html pages:", len(urls))
# CSS / JS assets referenced by pages
assets = set(re.findall(r"""(?:href|src)=['"](https://funnano\.kaist\.ac\.kr/[^'"]+\.(?:css|js)(?:\?[^'"]*)?)['"]""", html_all))
for a in sorted(assets):
    path = urllib.parse.urlparse(a).path.lstrip("/")
    try: save(os.path.join(RAW, "assets", path), get(a))
    except Exception as e: print("asset fail", a, e)
print("assets:", len(assets))
# images: everything under wp-content/uploads referenced in HTML (src + srcset) + media originals
imgs = set(re.findall(r"https://funnano\.kaist\.ac\.kr/wp-content/uploads/[^\s'\"),]+", html_all))
imgs |= {m["source_url"] for m in media}
ok = fail = 0
for u in sorted(imgs):
    path = urllib.parse.unquote(urllib.parse.urlparse(u).path).lstrip("/")
    dest = os.path.join(RAW, path)
    if os.path.exists(dest): ok += 1; continue
    try: save(dest, get(u)); ok += 1
    except Exception as e: fail += 1; print("img fail", u, e)
print("images ok:", ok, "fail:", fail)
