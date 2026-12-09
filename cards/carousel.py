"""Carousels in the navy style (Ayo 2026-12-08: "lets go with navy", same look as the approved news carousels in news.py; was the 29 Nov wave style (Ayo 2026-11-29: "Ensure that all future carousels follow this new style"; replaces the flat blue cards).
python3 carousel.py posts.json outdir. Each post: {id, lane, text}. Text is already public on X and Threads.
Slides: 1 cover (picture + photo badge + the first sentence as the headline), one slide per next sentence (at most 4), last slide = the name slide (photo, NAME_LINE, handle; was "Follow for more" until 9 Dec).
Cover picture: kie.ai Seedream when KIE_API_KEY is set (about 7 credits, $0.035); if it fails or there is no key, a text cover. Never stops posting.
Backgrounds: the 4 wave styles from Ayo's reference picture, shuffled per slide. A slide that fails its layout check fails the whole carousel.
Writes <id>-1.jpg ... <id>-N.jpg and report.json rows {id, lane, ok, slides, cover, text, why}.
"""
import json, os, re, sys, pathlib, time, urllib.request, urllib.parse, html
from playwright.sync_api import sync_playwright

H = pathlib.Path(__file__).resolve().parent
NAVY, CORAL, PEACH, BLUE = "#141a3a", "#ff8a6b", "#ffd7c2", "#4d6aa7"  # navy family from news.py (Ayo 2026-12-08)
INK, PALE = "#ffffff", "#bcc4db"
BASE = f"background:radial-gradient(900px 700px at 85% 8%,rgba(77,106,167,.42),transparent 70%),radial-gradient(700px 600px at 10% 100%,rgba(77,106,167,.18),transparent 70%),{NAVY}"
GRAIN = ("<svg class='grain' width='1080' height='1350'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter>"
         "<rect width='100%' height='100%' filter='url(#n)'/></svg>")
WAVES = [
    "<path d='M0 1010 C260 930 470 1000 680 1090 C840 1160 960 1170 1080 1130 L1080 1350 L0 1350Z' fill='#dce4f7'/>"
    "<path d='M0 1110 C240 1040 460 1110 660 1190 C820 1250 960 1250 1080 1215 L1080 1350 L0 1350Z' fill='#b9c8ee'/>"
    "<path d='M0 1215 C220 1165 430 1220 640 1280 C800 1325 950 1320 1080 1295 L1080 1350 L0 1350Z' fill='#8aa2dd'/>",
    "<path d='M600 0 C760 70 900 150 1080 160 L1080 0Z' fill='#dfe6f8'/><path d='M820 0 C900 50 990 85 1080 90 L1080 0Z' fill='#c3d0f0'/>"
    "<path d='M560 1350 C760 1290 930 1230 1080 1120 L1080 1350Z' fill='#e2e8f8'/>",
    "<path d='M-100 380 C300 300 700 520 1180 420 L1180 470 C700 580 300 360 -100 450Z' fill='#ffffff' opacity='.55'/>",
    "<path d='M0 1180 C300 1150 600 1120 1080 980 L1080 1350 L0 1350Z' fill='#c9d5f2'/>"
    "<path d='M330 1350 C560 1250 820 1140 1080 1050 L1080 1350Z' fill='#4d6ec4'/><path d='M560 1350 C760 1270 930 1200 1080 1150 L1080 1350Z' fill='#2f4c9e'/>",
]
NUM = r"(?<![\w$.])\$?\d(?:[\d,.]*\d)?%?"  # only real digits go coral ("every one", "a quick one" are not numbers)


# Ayo 2026-12-09 ("lets remove anything follow for more ... looks unprofessional like I am just doing it for followers", then picked
# option 2 of the samples): the last slide no longer asks for a follow; it says who Ayo is in his LinkedIn headline's words.
NAME_LINE = "I automate the <em>manual work</em> in small businesses"


def sentences(text, split_one=True):
    t = re.sub(r"(\s#\w+)+\s*$", "", text.strip())
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", re.sub(r"\s*\n+\s*", " ", t)) if p.strip()]
    if split_one and len(parts) == 1:  # one sentence: the hook goes on the cover, the reason on slide 2, every word kept in order
        m = re.match(r"(.+?,)\s((?:because|but|so)\s.+)$", parts[0])
        if m: parts = [m.group(1), m.group(2)]
    return parts


def accent(s, cover=False):
    s = html.escape(s).replace(",", "<span class='c'>,</span>")
    s = re.sub(NUM, lambda m: f"<em>{m.group(0)}</em>", s, flags=re.I)
    if not cover:  # the clause after but / because / so carries the point: peach highlight
        s = re.sub(r"(,?\s(?:but|because|so)\s)(.+?)([.!?]?)$", lambda m: f"{m.group(1).rstrip()} <mark>{m.group(2).strip()}{m.group(3)}</mark>", s, count=1)
    return s


def real_picture(url, out):
    """The picture the source page itself shows (og:image / twitter:image). Free. None when the page has none or it is too small."""
    try:
        page = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(600000).decode("utf8", "ignore")
        m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)', page) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']', page)
        if not m: return None, "source page has no picture"
        img = urllib.request.urlopen(urllib.request.Request(urllib.parse.urljoin(url, html.unescape(m.group(1))), headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        if len(img) < 20000: return None, "source picture too small"
        out.write_bytes(img); return out, "real"
    except Exception as e:
        return None, "source picture error: " + str(e)[:100]


KIE_CAP = int(os.environ.get("KIE_DAILY_CAP", "5"))  # Ayo 2026-11-29 "i dont want wasting of kie AI credits": at most 5 paid covers a day
def kie_allowed():
    f = H / "out" / "kie_log.json"; log = json.loads(f.read_text()) if f.exists() else {}
    day = time.strftime("%Y-%m-%d", time.gmtime()); return log.get(day, 0) < KIE_CAP, f, log, day


def kie_cover(sentence, out):
    ok_, f, log, day = kie_allowed()
    if not ok_: return None, f"kie daily cap of {KIE_CAP} reached"
    r = _kie(sentence, out)
    if r[0]: log[day] = log.get(day, 0) + 1; f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(dict(list(log.items())[-30:])))
    return r


def _kie(sentence, out):
    key = os.environ.get("KIE_API_KEY")
    if not key: return None, "no KIE_API_KEY"
    prompt = ("Photorealistic editorial photograph for a small business owner's social media post about this idea: \"" + sentence + "\". "
              "Show one real scene that fits the idea: a small business owner at work in a shop, studio, office or at a desk, natural warm light, "
              "shallow depth of field, calm and premium. Absolutely no text, no letters, no words, no numbers, no logos, no signs, no screens with writing.")
    try:
        body = json.dumps({"model": "seedream/5-pro-text-to-image", "input": {"prompt": prompt, "aspect_ratio": "4:3", "quality": "basic"}}).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request("https://api.kie.ai/api/v1/jobs/createTask", data=body, method="POST",
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}), timeout=60))
        tid = (r.get("data") or {}).get("taskId")
        if not tid: return None, "kie refused: " + json.dumps(r)[:120]
        for _ in range(30):
            time.sleep(6)
            d = json.load(urllib.request.urlopen(urllib.request.Request("https://api.kie.ai/api/v1/jobs/recordInfo?taskId=" + tid, headers={"Authorization": "Bearer " + key}), timeout=60))["data"]
            if d.get("state") == "success":
                url = json.loads(d["resultJson"])["resultUrls"][0]
                out.write_bytes(urllib.request.urlopen(url, timeout=120).read()); return out, "kie"
            if d.get("state") in ("fail", "failed", "error"): return None, "kie failed: " + str(d.get("failMsg"))[:120]
        return None, "kie timed out"
    except Exception as e:
        return None, "kie error: " + str(e)[:120]


CSS = f"""
@font-face{{font-family:Anton;src:url('{(H/'fonts/Anton-Regular.ttf').as_uri()}')}}
@font-face{{font-family:Inter;src:url('{(H/'fonts/Inter.ttf').as_uri()}')}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1350px;overflow:hidden}}
body{{position:relative;font-family:Inter;color:{INK};background:{NAVY}}}
.bg{{position:absolute;inset:0;{BASE}}} .grain{{position:absolute;inset:0;opacity:.09;mix-blend-mode:overlay}}
.media{{position:absolute;left:0;top:0;width:1080px;object-fit:cover}}
.real{{position:absolute;left:70px;width:940px;object-fit:contain;border-radius:24px;background:#fff;box-shadow:0 24px 60px rgba(0,0,0,.45)}}
.fade{{position:absolute;left:0;width:1080px;height:260px;background:linear-gradient(to bottom,rgba(20,26,58,0),{NAVY})}}
.badge{{position:absolute;left:50%;transform:translateX(-50%);width:180px;height:180px;border-radius:50%;border:6px solid #fff;overflow:hidden;box-shadow:0 14px 40px rgba(0,0,0,.5)}}
.badge img{{width:100%;height:100%;object-fit:cover}}
.box{{position:absolute;left:70px;right:70px;display:flex;flex-direction:column;justify-content:center}}
h1{{text-wrap:balance;font-family:Anton;font-weight:400;text-transform:uppercase;line-height:1.14;letter-spacing:.5px;width:100%}}
h1 em,h2 em{{font-style:normal;color:{CORAL}}} .p{{display:block;text-wrap:balance}} .p+.p{{margin-top:.55em}} .c{{margin-right:.02em}}
h2{{text-wrap:balance;font-family:Anton;font-weight:400;text-transform:uppercase;line-height:1.28;letter-spacing:.4px;width:100%}}
h2 mark{{background:linear-gradient(to bottom,transparent 8%,{PEACH} 8%,{PEACH} 92%,transparent 92%);color:{NAVY};padding:0 .12em;box-decoration-break:clone;-webkit-box-decoration-break:clone}}
.foot{{position:absolute;left:70px;right:70px;bottom:48px;display:flex;align-items:center;gap:16px;font-weight:700;font-size:24px;color:{INK}}}
.foot img{{width:48px;height:48px;border-radius:50%;object-fit:cover;border:2px solid #fff}}
.foot .n{{margin-left:auto;opacity:.75;font-weight:600}}
.card{{position:absolute;left:70px;right:70px;background:#fff;color:#0f1419;border-radius:28px;padding:44px 48px;box-shadow:0 24px 60px rgba(0,0,0,.45)}}
.card .hd{{display:flex;align-items:center;gap:18px;margin-bottom:24px}} .card .hd img,.card .hd .av{{width:84px;height:84px;border-radius:50%;object-fit:cover;background:{BLUE};color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:36px}}
.card .nm{{font-weight:800;font-size:38px}} .card .hn{{font-size:28px;color:#536471;font-weight:500}} .card .tx{{font-size:44px;line-height:1.36;font-weight:500;overflow:hidden}}
.card .tx mark{{background:{PEACH};color:{NAVY};padding:2px 6px;border-radius:6px}} .card .meta{{margin-top:24px;font-size:26px;color:#536471;font-weight:600}}
.pill{{background:{CORAL};color:{NAVY};font-weight:800;font-size:42px;padding:22px 70px;border-radius:999px}}
"""
FIT = """(id)=>{const e=document.getElementById(id),b=e.parentElement;let s=parseFloat(getComputedStyle(e).fontSize);
while((e.scrollHeight>b.clientHeight||e.scrollWidth>b.clientWidth)&&s>40){s-=2;e.style.fontSize=s+'px';}
return {size:s,fits:e.scrollHeight<=b.clientHeight&&e.scrollWidth<=b.clientWidth}}"""


ORPHAN = """()=>{const t=document.getElementById('t');const blocks=t.querySelectorAll('.p').length?[...t.querySelectorAll('.p')]:[t];
for(const b of blocks){const r=document.createRange();r.selectNodeContents(b);const rs=[...r.getClientRects()];const rows={};
for(const x of rs){const k=Math.round(x.top/10);rows[k]=Math.max(rows[k]||0,0)+x.width;}const w=Object.keys(rows).sort((a,b)=>a-b).map(k=>rows[k]);
if(w.length>1&&w[w.length-1]<0.3*Math.max(...w))return true;}return false;}"""


def page(i, inner):
    v = (i - 1) % 4
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='bg'></div>"
            f"{GRAIN}{inner}</body></html>"), v  # navy: no waves (Ayo 2026-12-08)


def foot(i, n, v):
    col = ""
    return f"<div class='foot'><img src='{(H/'avatar.png').as_uri()}'>@ayo_deshina<span class='n' style='{col}'>{i}/{n}</span></div>"


def shoot(b, out, name, doc, why, label):
    hf = out / (name + ".html"); hf.write_text(doc)
    g = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2); g.goto(hf.as_uri()); g.evaluate("document.fonts.ready"); g.wait_for_timeout(200)
    if g.query_selector("h1,h2") and not g.evaluate("document.fonts.check('40px Anton')"): why.append(f"{label}: Anton font missing")
    if g.query_selector("#t") and not g.evaluate(FIT, "t")["fits"]: why.append(f"{label}: text does not fit")
    if g.query_selector("#t") and g.evaluate(ORPHAN): why.append(f"{label}: a word sits alone on the last line")
    g.screenshot(path=str(out / (name + ".jpg")), type="jpeg", quality=95); g.close(); hf.unlink()


def single(post, out, b):
    """Ayo 2026-11-29: a short motivation or opinion post is ONE picture in the wave style (no slides, no paid picture)."""
    ss = sentences(post["text"], split_one=False)
    if not ss: raise ValueError("no sentences")
    v = sum(map(ord, post["id"])) % 3  # the 3 light backgrounds: on the deep blue wave the handle and last line were hard to read
    body = "".join(f"<span class='p'>{accent(x, i == 0)}</span>" for i, x in enumerate(ss))
    inner = (f"<div class='badge' style='top:110px;width:160px;height:160px'><img src='{(H/'avatar.png').as_uri()}'></div>"
             f"<div class='box' style='top:320px;bottom:150px;justify-content:center;text-align:center'><h2 id='t' style='font-size:130px'>{body}</h2></div>")
    doc, _ = page(v + 1, inner + f"<div class='foot' style='justify-content:center'><img src='{(H/'avatar.png').as_uri()}'>@ayo_deshina</div>")
    why = []
    for size in (130, 118, 108, 98, 90, 82):  # a word alone on the last line: try smaller letters before giving up
        why = []; shoot(b, out, post["id"], doc.replace("font-size:130px", f"font-size:{size}px"), why, "card")
        if not any("alone" in w for w in why): break
    return {"slides": 1, "images": [post["id"] + ".jpg"], "cover": "single", "why": why}


RECEIPT_JS = """(target) => {
 const words = (t) => new Set(t.toLowerCase().match(/[a-z0-9]{4,}/g) || []);
 const want = words(target); let best = null, score = 0;
 const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
 while (w.nextNode()) { const n = w.currentNode; const el = n.parentElement; if (!el || el.closest('nav,header,footer,script,style')) continue;
  for (const s of n.data.split(/(?<=[.!?])\\s+/)) { if (s.length < 25 || s.length > 220) continue;
   let k = 0; for (const x of words(s)) if (want.has(x)) k++; if (k > score) { score = k; best = {n, s}; } } }
 if (!best || score < 2) return null;
 const i = best.n.data.indexOf(best.s), r = document.createRange(); r.setStart(best.n, i); r.setEnd(best.n, i + best.s.length);
 const m = document.createElement('mark'); m.style.cssText = 'background:#ffd7c2;color:inherit;padding:0 3px;border-radius:4px';
 r.surroundContents(m); m.scrollIntoView({block:'center'}); return {score, text: best.s}; }"""


# Ayo 2026-12-01: the Make.com proof slide went out covered by a cookie banner. Before any page screenshot, press the
# banner's own accept button, then hide anything still pinned over the page (fixed or sticky boxes, dialogs).
CLEAR_JS = """() => {
 const words = /^(accept( all)?( cookies)?|allow( all)?|agree|i agree|understood|got it|ok|okay|close|dismiss|continue|accept & close)$/i;
 for (const el of document.querySelectorAll('button,a,[role=button],input[type=button],input[type=submit]')) {
   const t = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
   if (t && t.length < 30 && words.test(t)) { try { el.click(); } catch (e) {} }
 }
 for (const el of document.querySelectorAll('body *')) {
   const cs = getComputedStyle(el);
   if ((cs.position === 'fixed' || cs.position === 'sticky') && el.offsetHeight > 40 && el.offsetHeight < innerHeight * 0.6 && el.offsetTop > innerHeight * 0.25) el.style.setProperty('display', 'none', 'important');
   const id = ((el.id || '') + ' ' + (el.className && el.className.baseVal === undefined ? el.className : '')).toLowerCase();
   if (/cookie|consent|gdpr|onetrust|cmp-|truste|osano|didomi/.test(id)) el.style.setProperty('display', 'none', 'important');
 }
 document.documentElement.style.overflow = 'auto'; document.body.style.overflow = 'auto';
}"""

def clear_page(g):
    try: g.evaluate(CLEAR_JS); g.wait_for_timeout(800); g.evaluate(CLEAR_JS); g.wait_for_timeout(300)
    except Exception: pass


# Ayo 2026-12-01: the cover screenshot showed Make's "Rate our Help Center" button sitting on its "Copy" button.
# Hide small page widgets (buttons, inputs, icons, menus) so the picture is the article only.
CHROME_JS = """() => {
 for (const el of document.querySelectorAll('button,[role=button],input,select,iframe')) el.style.setProperty('display','none','important');
 for (const el of document.querySelectorAll('body *')) {
   const cs = getComputedStyle(el), tag = ((el.id || '') + ' ' + (el.className || '').toString()).toLowerCase();
   // small pinned widgets anywhere (feedback, rating, chat buttons such as Make's tally-widget-button), and known widget names
   if ((cs.position === 'fixed' || cs.position === 'sticky') && el.offsetWidth < 420 && el.offsetHeight < 140) el.style.setProperty('display','none','important');
   if (/tally|intercom|crisp|drift|hubspot-messages|feedback|rating|chat-widget|launcher/.test(tag)) el.style.setProperty('display','none','important');
   const t = (el.innerText || '').trim();
   if (t && t.length < 40 && el.offsetWidth < 520 && /^(rate our|copy|share|feedback|was this|print|edit)/i.test(t)) el.style.setProperty('visibility','hidden','important');
 }
 // Ayo 2026-12-02: the Make Help Center cover showed its menu / search / open-in-new buttons; drop the site header and nav bars
 for (const el of document.querySelectorAll('header,nav,[role=banner],[role=navigation]')) if (el.offsetHeight < 200) el.style.setProperty('display','none','important');
 // Ayo 2026-12-02: Google's blog copy-link icon (an icon with no text) sat on the proof slide; hide icon-only links and share/copy controls
 for (const el of document.querySelectorAll('a,[aria-label],[data-tooltip],[title],uni-copy-link,share-button,copy-link')) {
   const lab = ((el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('title') || '') + ' ' + (el.getAttribute('data-tooltip') || '') + ' ' + el.tagName).toLowerCase();
   const iconOnly = !(el.innerText || '').trim() && el.querySelector('svg,img,i') && el.offsetWidth < 120 && el.offsetHeight < 120;
   if (iconOnly || /share|copy|link to|copy-link|copy link/.test(lab)) el.style.setProperty('visibility','hidden','important');
 }
}"""
# the y of the last whole text line above a frame height, so no line is cut in half by the card edge
CUT_JS = """(h) => {
 let cut = h; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
 while (w.nextNode()) { const n = w.currentNode; if (!n.textContent.trim()) continue;
   const r = document.createRange(); r.selectNodeContents(n);
   for (const b of r.getClientRects()) if (b.top < h && b.bottom > h - 2) cut = Math.min(cut, Math.floor(b.top) - 6); }
 return Math.max(240, cut);
}"""

def page_top(b, url, out):
    """Ayo 2026-12-01: a news cover with no picture is not allowed. When the source page has no picture of its own, the cover
    shows the top of the source page itself (its title and header), screenshotted after the cookie banner is cleared. Free."""
    try:
        g = b.new_page(viewport={"width": 820, "height": 520}, device_scale_factor=2.4)
        g.goto(url, wait_until="domcontentloaded", timeout=45000); g.wait_for_timeout(3000); clear_page(g)
        g.evaluate(CHROME_JS); g.wait_for_timeout(2500); clear_page(g); g.evaluate(CHROME_JS); g.evaluate("window.scrollTo(0,0)"); g.wait_for_timeout(300)  # late widgets (Make's rating frame loads after 3 s)
        # end the picture on a whole line: clip just above the first text line that the frame would cut
        cut = g.evaluate(CUT_JS, 430); g.screenshot(path=str(out), type="jpeg", quality=90, clip={"x": 0, "y": 0, "width": 820, "height": cut}); g.close()
        return (out, "real") if out.exists() and out.stat().st_size > 20000 else (None, "page top too small")
    except Exception as e:
        return None, "page top error: " + str(e)[:80]


def receipt(b, url, target, out):
    """Screenshot of the source page at phone width with the sentence closest to the post highlighted (Nate's proof slide). Free."""
    try:
        g = b.new_page(viewport={"width": 430, "height": 760}, device_scale_factor=2.2, is_mobile=True,
                       user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
        g.goto(url, wait_until="domcontentloaded", timeout=45000); g.wait_for_timeout(3500); clear_page(g)
        g.evaluate(CHROME_JS)  # Ayo 2026-12-02: proof slides showed page buttons (Google's copy-link icon); hide them before the highlight
        hit = g.evaluate(RECEIPT_JS, target); clear_page(g); g.evaluate(CHROME_JS); g.wait_for_timeout(500)
        if hit: g.screenshot(path=str(out))
        g.close(); return (out if hit else None), (hit or {}).get("text")
    except Exception as e:
        return None, None


def social_card(c, top, size=44, mark_first=True):
    """A real X post or Instagram caption drawn as a card (the data comes from the radar; nothing is invented)."""
    av = f"<img src='{html.escape(c['avatar'])}'>" if c.get("avatar") else f"<div class='av'>{html.escape((c.get('name') or '?')[0].upper())}</div>"
    raw = re.sub(r"\s+", " ", c["text"]).strip()
    if len(raw) > 300:  # end on a whole sentence, or a whole word with an ellipsis, never a line cut in half
        cut = raw[:300]; end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        raw = cut[:end + 1] if end > 120 else cut[:cut.rfind(" ")] + "…"
    tx = html.escape(raw)
    if mark_first:  # highlight the first sentence, the claim the slide is about
        m = re.match(r"(.+?[.!?])(\s|$)", tx)
        if m and len(m.group(1)) < 220: tx = f"<mark>{m.group(1)}</mark>" + tx[len(m.group(1)):]
    rp = f"<div class='hn' style='margin:-8px 0 14px'>Replying to <span style='color:#1D9BF0'>@{html.escape(c['reply_to'])}</span></div>" if c.get("reply_to") else ""
    return (f"<div class='card' style='top:{top}px'><div class='hd'>{av}<div><div class='nm'>{html.escape(c.get('name') or '')}</div>"
            f"<div class='hn'>@{html.escape(c.get('handle') or '')}</div></div></div>{rp}<div class='tx' style='font-size:{size}px;max-height:560px'>{tx}</div>"
            f"<div class='meta'>{html.escape(c.get('meta') or '')}</div></div>")


def post_cover(b, soc, out):
    """Ayo 2026-12-01 gap (d): an X or Instagram story with no picture of its own got a text cover, LOOK refused it, and it always
    fell back to the colour card. The real post itself, drawn as a card (radar data, nothing invented), is now the cover picture. Free."""
    try:
        doc, _ = page(1, "<style>.card{box-shadow:none!important;border-radius:0!important}</style>" + social_card(soc, 40))  # no shadow, square corners: the frame is rounded already; both showed as a line under the cover
        hf = out.parent / (out.stem + "-post.html"); hf.write_text(doc)
        g = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2.5); g.goto(hf.as_uri()); g.evaluate("document.fonts.ready"); g.wait_for_timeout(200)
        bb = g.query_selector(".card").bounding_box()  # 2 px inside every edge: the scaled edge rows showed the pale page as a line
        g.screenshot(path=str(out), type="jpeg", quality=92, clip={"x": bb["x"] + 2, "y": bb["y"] + 2, "width": bb["width"] - 4, "height": bb["height"] - 4}); g.close(); hf.unlink()
        return (out, "real") if out.exists() and out.stat().st_size > 20000 else (None, "post card too small")
    except Exception as e:
        return None, "post card error: " + str(e)[:80]


def proof(post, out, b):
    """Ayo 2026-11-29: posts with real material get a carousel with proof: cover with the source's own picture, the source page
    with the key line highlighted, the post's other sentences, the name slide."""
    ss = sentences(post["text"]); url = post["url"]; soc = post.get("social")
    # Ayo 2026-12-02 ("generate carousels for news before posting"): a news carousel the look refused is redrawn as a SAFE
    # carousel (text cover, the sentences, follow slide; no screenshots, so no page chrome can fail it), never the colour card
    safe = bool(post.get("safe"))
    if safe: soc = None
    if safe: pic, cover = None, "safe redraw"
    elif soc and soc.get("media"):  # the post's own picture (from X or the Instagram page) is the real picture
        try:
            f = out / (post["id"] + "-cover.jpg"); f.write_bytes(urllib.request.urlopen(urllib.request.Request(soc["media"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
            pic, cover = (f, "real") if f.stat().st_size > 20000 else (None, "source picture too small")
        except Exception as e: pic, cover = None, "source picture error"
    else:
        pic, cover = real_picture(url, out / (post["id"] + "-cover.jpg"))
    tried = [cover]
    if safe: pass
    elif not pic and not soc: pic, cover = page_top(b, url, out / f"{post['id']}-cover.jpg"); tried.append(cover)
    post_on_cover = False
    if not pic and soc and soc.get("text"):
        pic, cover = post_cover(b, soc, out / f"{post['id']}-cover.jpg"); tried.append(cover); post_on_cover = bool(pic)
    if not pic and not safe: pic, cover = kie_cover(ss[0], out / f"{post['id']}-cover.jpg"); tried.append(cover)
    if not pic: cover = "text (" + "; ".join(tried) + ")"
    rec, line = (None, None) if (soc or safe) else receipt(b, url, " ".join(ss), out / f"{post['id']}-receipt.png")
    av, site = (H / "avatar.png").as_uri(), urllib.parse.urlparse(url).netloc.replace("www.", "")
    real = cover == "real"
    def picture(h):
        return (f"<img class='real' style='top:70px;height:{h - 140}px' src='{pic.as_uri()}'>" if real
                else f"<img class='media' style='height:{h}px' src='{pic.as_uri()}'><div class='fade' style='top:{h - 260}px'></div>")
    slides = []
    if pic:
        slides.append((picture(640) + f"<div class='badge' style='top:550px'><img src='{av}'></div>"
                       f"<div class='box' style='top:770px;bottom:150px;justify-content:center;text-align:center'><h1 id='t' style='font-size:96px'>{accent(ss[0], True)}</h1></div>", "cover"))
    else:
        slides.append((f"<div class='badge' style='top:150px'><img src='{av}'></div>"
                       f"<div class='box' style='top:380px;bottom:170px;justify-content:center;text-align:center'><h1 id='t' style='font-size:140px'>{accent(ss[0], True)}</h1></div>", "cover"))
    if rec:
        slides.append((f"<img class='real' style='top:110px;height:1000px;object-fit:cover;object-position:center' src='{rec.as_uri()}'>"
                       "<div style='position:absolute;left:70px;width:940px;top:110px;height:110px;border-radius:24px 24px 0 0;background:linear-gradient(#fff,rgba(255,255,255,0))'></div>"
                       "<div style='position:absolute;left:70px;width:940px;top:1000px;height:110px;border-radius:0 0 24px 24px;background:linear-gradient(rgba(255,255,255,0),#fff)'></div>"
                       f"<p style='position:absolute;left:70px;top:1140px;font-size:30px;font-weight:700;color:{PALE}'>{html.escape(site)}</p>", "proof"))
    if soc:  # Nate's proof: the real post, then what people replied (real replies only)
        if not post_on_cover: slides.append((social_card(soc, 300), "proof"))  # the cover already shows the post: replies only
        for r in (soc.get("replies") or [])[:2]:
            slides.append((social_card({**r, "reply_to": soc.get("handle")}, 380, 42, False), "proof"))
    for x in ss[1:1 + max(0, 4 - len(slides))]:  # at most 5 slides: the scheduler's run budget fits a 5 slide carousel on all three platforms in one run
        slides.append((f"<div class='box' style='top:150px;bottom:190px'><h2 id='t' style='font-size:150px'>{accent(x)}</h2></div>", "point"))
    # Ayo 2026-12-01: the follow slide repeated the cover screenshot; it carries only the photo, the name line (since 9 Dec) and the handle
    top = f"<div class='badge' style='top:380px'><img src='{av}'></div>"
    y = 640
    slides.append((top + f"<div style='position:absolute;left:0;right:0;top:{y}px;display:flex;flex-direction:column;align-items:center;gap:60px'>"
                   f"<div style='padding:0 120px;box-sizing:border-box;width:100%'><h1 style='font-size:96px;line-height:1.08;text-align:center'>{NAME_LINE}</h1></div><div class='pill'>@ayo_deshina</div></div>", "follow"))
    n, names, why = len(slides), [], []
    for i, (inner, kind) in enumerate(slides, 1):
        doc, v = page(i, inner + (foot(i, n, (i - 1) % 4) if kind in ("proof", "point") else ""))
        shoot(b, out, f"{post['id']}-{i}", doc, why, f"slide {i}"); names.append(f"{post['id']}-{i}.jpg")
    return {"slides": n, "images": names, "cover": cover, "proof_line": line, "why": why}


def build(post, out, b):
    if post.get("mode") == "single": return single(post, out, b)
    if post.get("mode") == "proof": return proof(post, out, b)
    ss = sentences(post["text"])
    if not ss: raise ValueError("no sentences")
    body = ss[1:5]
    n = 2 + len(body)
    # Ayo 2026-11-29: the real picture from the news or post first; kie.ai only when there is none; text cover if both fail
    pic, cover, tried = None, "off", []
    if post.get("picture", True):
        if post.get("url"):
            pic, cover = real_picture(post["url"], out / f"{post['id']}-cover.jpg"); tried.append(cover)
        if not pic:
            pic, cover = kie_cover(ss[0], out / f"{post['id']}-cover.jpg"); tried.append(cover)
        if not pic: cover = "text (" + "; ".join(tried) + ")"
    av = (H / "avatar.png").as_uri()
    slides = []
    # 1 cover
    real = cover == "real"
    # a real picture often carries its own text: show it whole as a card, never cropped
    def picture(h):
        return (f"<img class='real' style='top:70px;height:{h - 140}px' src='{pic.as_uri()}'>" if real
                else f"<img class='media' style='height:{h}px' src='{pic.as_uri()}'><div class='fade' style='top:{h - 260}px'></div>")
    if pic:
        inner = (picture(640) +
                 f"<div class='badge' style='top:550px'><img src='{av}'></div>"
                 f"<div class='box' style='top:770px;bottom:150px;justify-content:center;text-align:center'><h1 id='t' style='font-size:96px'>{accent(ss[0], True)}</h1></div>")
    else:
        inner = (f"<div class='badge' style='top:150px'><img src='{av}'></div>"
                 f"<div class='box' style='top:380px;bottom:170px;justify-content:center;text-align:center'><h1 id='t' style='font-size:140px'>{accent(ss[0], True)}</h1></div>")
    slides.append((inner, True))
    for s in body:
        slides.append((f"<div class='box' style='top:150px;bottom:190px'><h2 id='t' style='font-size:150px'>{accent(s)}</h2></div>", False))
    top = (picture(720) +
           f"<div class='badge' style='top:630px'><img src='{av}'></div>") if pic else f"<div class='badge' style='top:380px'><img src='{av}'></div>"
    y = 850 if pic else 640
    slides.append((top + f"<div style='position:absolute;left:0;right:0;top:{y}px;display:flex;flex-direction:column;align-items:center;gap:60px'>"
                   f"<div style='padding:0 120px;box-sizing:border-box;width:100%'><h1 style='font-size:{80 if pic else 96}px;line-height:1.08;text-align:center'>{NAME_LINE}</h1></div><div class='pill'>@ayo_deshina</div></div>", None))
    names, why = [], []
    for i, (inner, is_cover) in enumerate(slides, 1):
        doc, v = page(i, inner + (foot(i, n, (i - 1) % 4) if is_cover is False else ""))
        hf = out / f"{post['id']}-{i}.html"; hf.write_text(doc)
        g = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2); g.goto(hf.as_uri()); g.evaluate("document.fonts.ready"); g.wait_for_timeout(200)
        if not g.evaluate("document.fonts.check('40px Anton')"): why.append(f"slide {i}: Anton font missing")
        if g.query_selector("#t"):
            f = g.evaluate(FIT, "t")
            if not f["fits"]: why.append(f"slide {i}: text does not fit")
        nm = f"{post['id']}-{i}.jpg"; g.screenshot(path=str(out / nm), type="jpeg", quality=95); g.close(); hf.unlink(); names.append(nm)
    return {"slides": len(names), "images": names, "cover": cover, "why": why}


if __name__ == "__main__":
    posts = json.load(open(sys.argv[1])); O = pathlib.Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True); rep = []
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel=os.environ.get("CHROME_CHANNEL", "chrome"))  # the GitHub runner has Chrome, like the old render.py
        except Exception: b = p.chromium.launch()
        for x in posts:
            r = {"id": x["id"], "lane": x.get("lane"), "ok": False}
            try:
                r.update(build(x, O, b)); r["ok"] = not r["why"]
            except Exception as e:
                r["why"] = [str(e)[:160]]
            rep.append(r); print(r["id"], r["ok"], r.get("slides"), r.get("cover"), r.get("why"), flush=True)
        b.close()
    json.dump(rep, open(O / "report.json", "w"), indent=1)
    sys.exit(0 if any(r["ok"] for r in rep) else 1)
