"""1회용: 내려받은 기존 화면(RAW)에서 디자인 자산을 뽑아 Hugo 사이트(SITE)에 넣는다 (D12: 지금 화면 그대로).
사용: python -I build_theme.py <RAW> <SITE>
만드는 것
  static/css/site.css      모든 페이지 공통 스타일 (테마 CSS + 페이지에 박혀 있던 스타일을 합친 것)
  static/css/carousel.css  Home 슬라이드용
  static/js/*.js           메뉴·맨 위로 버튼(테마 JS), 슬라이드(Swiper)
  layouts/_partials/header.html, footer.html
버전 표시(?ver=), generator, wp-json·xmlrpc·피드 링크, 이모지 스크립트, jQuery는 옮기지 않는다."""
import glob, os, re, shutil, sys, urllib.request, ssl
from bs4 import BeautifulSoup

RAW, SITE = sys.argv[1], sys.argv[2]
H = os.path.join(RAW, "html")
A = os.path.join(RAW, "assets")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def rd(p):
    return open(p, encoding="utf-8").read()


def wr(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def soup(name):
    return BeautifulSoup(rd(os.path.join(H, name)), "html.parser")


def split_rules(css):
    """top-level 규칙 단위로 자른다 (@media 블록은 통째로 하나)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, depth, start = [], 0, 0
    for i, ch in enumerate(css):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                out.append(css[start:i + 1].strip())
                start = i + 1
    return [r for r in out if r]


# ------------------------------------------------------------------ CSS
DROP_LINK = ("components/style", "preferences/style", "block-editor/style", "design-tokens",
             "popup-maker", "visual-portfolio", "wp-carousel-free", "fancybox")
DROP_STYLE_IDS = ("wp-emoji-styles-inline-css", "wp-carousel-free-inline-css")
pages = sorted(glob.glob(os.path.join(H, "*.html")))
pages = [p for p in pages if "page-portfolio" not in p]
order, chunks = [], {}           # key -> list of rule strings (union, first-seen order)
for p in pages:
    s = BeautifulSoup(rd(p), "html.parser")
    prev = None
    for el in s.find_all(["link", "style"]):
        if el.name == "link":
            if "stylesheet" not in (el.get("rel") or []):
                continue
            href = re.sub(r"\?.*", "", el["href"])
            if any(d in href for d in DROP_LINK):
                continue
            key = "file:" + href.split("funnano.kaist.ac.kr/")[1]
            body = None
        else:
            sid = el.get("id") or ""
            text = el.get_text()
            if sid in DROP_STYLE_IDS or sid.startswith("vp-") or "vp-portfolio" in text or "vp-lazyload" in text:
                continue
            key = "style:" + (sid or "body-" + re.sub(r"\W+", "", text[:40]))
            body = text
        if key not in chunks:
            chunks[key] = []
            # 앞 항목 바로 뒤에 끼워 넣어 원래 순서를 지킨다
            if prev in order:
                order.insert(order.index(prev) + 1, key)
            else:
                order.append(key)
        if body is not None:
            for r in split_rules(body):
                if r not in chunks[key]:
                    chunks[key].append(r)
        prev = key

parts = []
for key in order:
    if key.startswith("file:"):
        path = os.path.join(A, key[5:].replace("/", os.sep))
        css = rd(path)
        parts.append(f"/* {os.path.basename(path)} (Neve theme, GPL) */\n" + css)
    else:
        rules = chunks[key]
        if key == "style:core-block-supports-inline-css":
            gal = [r for r in rules if re.match(r"\.wp-block-gallery\.wp-block-gallery-\d+\{", r)]
            rules = [r for r in rules if r not in gal]
            if gal:
                rules.append(re.sub(r"^\.wp-block-gallery\.wp-block-gallery-\d+", ".wp-block-gallery.has-nested-images", gal[0]))
        parts.append(f"/* {key[6:]} */\n" + "\n".join(rules))
site_css = "\n\n".join(parts)
site_css = site_css.replace("https://funnano.kaist.ac.kr", "")
wr(os.path.join(SITE, "static", "css", "site.css"), site_css + "\n")

# 슬라이드 CSS
car = []
for f in ["swiper-bundle.min.css", "font-awesome.min.css", "wp-carousel-free-public.css"]:
    car.append(rd(os.path.join(A, "wp-content", "plugins", "wp-carousel-free", "public", "css", f)))
home = soup("page-home.html")
car.append(home.find("style", id="wp-carousel-free-inline-css").get_text())
car_css = "\n".join(car)
car_css = re.sub(r"src:url\(\.\./fonts/fontawesome-webfont\.eot\?v=4\.7\.0\);", "", car_css)
car_css = re.sub(r"src:url\(\.\./fonts/fontawesome-webfont\.eot\?#iefix&v=4\.7\.0\)[^;]*;",
                 "src:url(/fonts/fontawesome-webfont.woff2) format('woff2'),url(/fonts/fontawesome-webfont.woff) format('woff');", car_css)
car_css += "\n/* 사진 크게 보기 */\n.lb-overlay{position:fixed;inset:0;background:rgba(0,0,0,.85);display:flex;align-items:center;justify-content:center;z-index:99999;cursor:zoom-out}\n.lb-overlay img{max-width:92vw;max-height:92vh;box-shadow:0 0 30px rgba(0,0,0,.5)}\n"
wr(os.path.join(SITE, "static", "css", "carousel.css"), car_css)
for ext in ("woff2", "woff"):
    dst = os.path.join(SITE, "static", "fonts", f"fontawesome-webfont.{ext}")
    if not os.path.exists(dst):
        url = f"https://funnano.kaist.ac.kr/wp-content/plugins/wp-carousel-free/public/fonts/fontawesome-webfont.{ext}?v=4.7.0"
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "funnano-migration/1.0"}), context=CTX, timeout=60).read()
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(data)

# ------------------------------------------------------------------ JS
js = os.path.join(SITE, "static", "js")
os.makedirs(js, exist_ok=True)
shutil.copyfile(os.path.join(A, "wp-content", "themes", "neve", "assets", "js", "build", "modern", "frontend.js"), os.path.join(js, "neve-frontend.js"))
shutil.copyfile(os.path.join(A, "wp-content", "themes", "neve", "assets", "js", "build", "modern", "scroll-to-top.js"), os.path.join(js, "scroll-to-top.js"))
shutil.copyfile(os.path.join(A, "wp-content", "plugins", "wp-carousel-free", "public", "js", "swiper-bundle.min.js"), os.path.join(js, "swiper-bundle.min.js"))

# ------------------------------------------------------------------ header / footer
s = soup("page-members.html")
header = s.find("header", class_="header")
caret = s.select_one(".caret-wrap .caret")
caret_html = str(caret)
# 로고
for img in header.select("img.neve-site-logo"):
    img["src"] = "/uploads/2021/07/funnano-logo-new.png"
    for a in ("decoding", "fetchpriority", "srcset", "sizes", "data-variant"):
        img.attrs.pop(a, None)
for a in header.select("a.brand"):
    a["href"] = "/"
# 메뉴(데스크톱·모바일 두 곳) → menu 부분 템플릿
for i, ul in enumerate(header.select("ul.nav-ul")):
    placeholder = f"@@MENU:{ul.get('id')}:{' '.join(ul.get('class'))}@@"
    ul.replace_with(placeholder)
hh = str(header)
hh = re.sub(r"@@MENU:([^:]*):([^@]*)@@",
            lambda m: '{{ partial "menu.html" (dict "page" . "id" "' + m.group(1) + '" "class" "' + m.group(2) + '") }}', hh)
wr(os.path.join(SITE, "layouts", "_partials", "header.html"), hh + "\n")
wr(os.path.join(SITE, "layouts", "_partials", "caret.html"), caret_html + "\n")
footer = s.find("footer", id="site-footer")
wr(os.path.join(SITE, "layouts", "_partials", "footer.html"),
   str(s.find(id="scroll-to-top")) + "\n" + str(footer) + "\n")
print("site.css", len(site_css), "bytes; sections:", [k for k in order])
