"""News carousels built per story the way Nate Herk's guide describes (Ayo 2026-12-08: "rebuild the news lane").
The writer (Claude) decides the story, the format and every beat in a spec; this file only draws what the spec says.

python3 cards/news.py <post folder>   (the folder holds spec.json and the assets it names)
spec.json = {"id", "format", "caption", "slides": [
  {"type": "cover",   "image": "hero.jpg", "badges": ["a.png", "b.png"], "headline": "...", "accent": ["phrase"]},
  {"type": "tweet",   "line": "...", "accent": [...], "tweet": {"name","handle","avatar","verified","text","date","likes","views","image"}},
  {"type": "receipt", "line": "...", "accent": [...], "url": "https://...", "target": "sentence to highlight", "site": "anthropic.com"},
  {"type": "photo",   "line": "...", "accent": [...], "image": "x.jpg", "credit": "..."},
  {"type": "follow"}]}
Rules from the guide, kept here so a spec cannot break them: 1080x1350, one accent phrase per slide, every body slide has a picture,
words sit on the frame only as tall as the text, live counts are written as a floor ("23,800+"), the footer carries Ayo's photo.
A slide that does not fit, a missing picture or a failed receipt fails the whole post: it is never redrawn as text (the Gemini post, 7 Dec).
Writes <folder>/out/01.jpg ... and <folder>/out/report.json {ok, slides, why}.
"""
import json, os, sys, html, re, pathlib
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from carousel import H, RECEIPT_JS, CHROME_JS, clear_page, page_top


# Highlight the whole target sentence even when it runs through bold words or links (8 Dec: the Scarlet page's sentence had bold
# product names, and the old one-text-node highlight started mid-sentence). Best matching block, best sentence in it, every text
# piece inside that sentence wrapped in its own mark.
MARK_JS = """(target) => {
 const W = t => (t.toLowerCase().match(/[a-z0-9]{4,}/g) || []); const want = new Set(W(target)); if (want.size < 3) return null;
 let best = null, bs = 0;
 for (const el of document.querySelectorAll('p,li,blockquote,td,dd,figcaption,h2,h3,h4')) {
   if (el.closest('nav,header,footer')) continue; const t = el.textContent; if (t.length > 1500) continue;
   const have = new Set(W(t)); let k = 0; for (const w of want) if (have.has(w)) k++;
   if (k > bs || (k === bs && best && t.length < best.textContent.length)) { bs = k; best = el; } }
 if (!best || bs < Math.max(3, want.size * 0.6)) return null;
 const text = best.textContent; let s0 = 0, s1 = text.length, sk = -1;
 const re = /[^.!?]+[.!?]*/g; let m; while ((m = re.exec(text))) { let k = 0; const h = new Set(W(m[0])); for (const w of want) if (h.has(w)) k++;
   if (k > sk) { sk = k; s0 = m.index; s1 = m.index + m[0].length; } }
 while (s0 < s1 && /\s/.test(text[s0])) s0++; while (s1 > s0 && /\s/.test(text[s1 - 1])) s1--;
 const nodes = []; const w = document.createTreeWalker(best, NodeFilter.SHOW_TEXT); let pos = 0;
 while (w.nextNode()) { const n = w.currentNode, a = pos, z = pos + n.data.length; pos = z; if (z <= s0 || a >= s1) continue; nodes.push([n, Math.max(0, s0 - a), Math.min(n.data.length, s1 - a)]); }
 for (const [n, a, z] of nodes) { if (z <= a || !n.data.slice(a, z).trim()) continue; const r = document.createRange(); r.setStart(n, a); r.setEnd(n, z);
   const mk = document.createElement('mark'); mk.style.cssText = 'background:#ffd7c2;color:inherit;padding:0;border-radius:3px;box-decoration-break:clone;-webkit-box-decoration-break:clone'; r.surroundContents(mk); }
 const first = document.querySelector('mark'); if (!first) return null; first.scrollIntoView({block: 'center'});
 return {score: bs, text: text.slice(s0, s1)}; }"""


def page_receipt(b, url, target, out):
    """Phone-width screenshot of the source page cropped around the highlighted sentence (the shared receipt() lost the
    highlight: the page scrolled back after the cookie clean-up, 8 Dec). Crop is taken from the full page, so scrolling cannot move it."""
    try:
        g = b.new_page(viewport={'width': 430, 'height': 760}, device_scale_factor=2.2, is_mobile=True,
                       user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
        g.goto(url, wait_until='domcontentloaded', timeout=45000); g.wait_for_timeout(3500)
        clear_page(g); g.evaluate(CHROME_JS); clear_page(g); g.evaluate(CHROME_JS)
        hit = g.evaluate(MARK_JS, target) or g.evaluate(RECEIPT_JS, target)
        if not hit: g.close(); return None, None
        g.wait_for_timeout(400)
        # crop edges are moved off any line of text they would cut, so the card shows only whole lines (8 Dec: half lines at the edges);
        # the lines around the highlight still stop mid sentence, so the card fades its top and bottom 60px to white (.rc::before/::after,
        # LOOK.md rule 6, the look refused w261204a01/a02 for it on 8 Dec)
        r = g.evaluate("""()=>{const ms=[...document.querySelectorAll('mark')],m=ms[0],r0=ms[0].getBoundingClientRect(),r1=ms[ms.length-1].getBoundingClientRect();
          const b={top:Math.min(...ms.map(x=>x.getBoundingClientRect().top)),bottom:Math.max(...ms.map(x=>x.getBoundingClientRect().bottom))};let y0=b.top-28,y1=b.bottom+28;
          const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);const lines=[];
          while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim()||ms.some(x=>x.contains(n)))continue;const rg=document.createRange();rg.selectNodeContents(n);
            for(const q of rg.getClientRects()){if(q.bottom>b.top-120&&q.top<b.bottom+120&&q.width>0)lines.push([q.top,q.bottom]);}}
          for(const [t,bt] of lines){if(t<y0&&bt>y0)y0=bt+1;}
          for(const [t,bt] of lines){if(t<y1&&bt>y1)y1=t-1;}
          y0=Math.min(y0,b.top-6);y1=Math.max(y1,b.bottom+6);return {y:y0+scrollY,h:y1-y0}}""")
        y0 = max(0, r['y']); h = r['h']
        g.screenshot(path=str(out), full_page=True, clip={'x': 0, 'y': y0, 'width': 430, 'height': h}); g.close()
        return out, hit.get('text')
    except Exception as e:
        print('receipt error', e); return None, None

INK, FRAME, ACCENT, PALE = "#ffffff", "#141a3a", "#ff8a6b", "#bcc4db"   # Ayo's navy family + a coral that reads on navy
CSS = f"""
@font-face{{font-family:Anton;src:url('{(H/'fonts/Anton-Regular.ttf').as_uri()}')}}
@font-face{{font-family:Inter;src:url('{(H/'fonts/Inter.ttf').as_uri()}')}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1350px;overflow:hidden;background:{FRAME};font-family:Inter;color:{INK}}}
.bg{{position:absolute;inset:0;background:radial-gradient(900px 700px at 85% 8%,rgba(77,106,167,.42),transparent 70%),radial-gradient(700px 600px at 10% 100%,rgba(77,106,167,.18),transparent 70%),{FRAME}}}
.grain{{position:absolute;inset:0;opacity:.09;mix-blend-mode:overlay}}
h1,h2{{font-family:Anton;font-weight:400;text-transform:uppercase;letter-spacing:.5px;text-wrap:balance}}
h1 em,h2 em{{font-style:normal;color:{ACCENT}}}
.foot{{position:absolute;left:60px;right:60px;bottom:44px;display:flex;align-items:center;gap:22px}}
.foot i{{flex:1;height:2px;background:rgba(255,255,255,.28)}} .foot img{{width:58px;height:58px;border-radius:50%;border:3px solid #fff;object-fit:cover}}
.line{{position:absolute;left:64px;right:64px;top:110px}}
.vis{{position:absolute;left:52px;right:52px;border-radius:26px;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.45)}}
.tw{{background:#fff;color:#0f1419;padding:40px 44px}} .tw .hd{{display:flex;align-items:center;gap:20px}}
.tw .av{{width:96px;height:96px;border-radius:50%;object-fit:cover}} .tw .nm{{font-weight:800;font-size:38px;display:flex;align-items:center;gap:10px}}
.tw .hn{{font-size:30px;color:#536471;font-weight:500}} .tw .x{{margin-left:auto;font-size:54px;font-weight:900}}
.tw .tx{{font-size:42px;line-height:1.34;margin-top:26px;white-space:pre-wrap}} .tw .tx b{{color:#1d9bf0;font-weight:500}}
.tw .im{{margin-top:24px;width:100%;max-height:330px;object-fit:cover;border-radius:18px}}
.tw .mt{{margin-top:24px;padding-top:20px;border-top:2px solid #eff3f4;font-size:30px;color:#536471;display:flex;gap:34px;font-weight:600}}
.tw .mt span b{{color:#0f1419}}
.rc{{background:#fff;padding:0}} .rc img{{display:block;width:100%}} .rc::before,.rc::after{{content:'';position:absolute;left:0;right:0;height:60px;z-index:2;pointer-events:none}} .rc::before{{top:0;background:linear-gradient(180deg,#fff 45%,rgba(255,255,255,0))}} .rc::after{{bottom:0;background:linear-gradient(0deg,#fff 45%,rgba(255,255,255,0))}} .site{{position:absolute;left:64px;font-size:30px;font-weight:700;color:{PALE}}}
"""
GRAIN = ("<svg class='grain' width='1080' height='1350'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter>"
         "<rect width='100%' height='100%' filter='url(#n)'/></svg>")
VERIFIED = "<svg width='34' height='34' viewBox='0 0 24 24'><path fill='#1d9bf0' d='M22.5 12.5c0-1.58-.88-2.95-2.18-3.66.15-.44.23-.91.23-1.4 0-2.21-1.71-4-3.82-4-.47 0-.92.08-1.34.25C14.82 2.42 13.53 1.5 12 1.5s-2.81.92-3.38 2.19c-.42-.17-.87-.25-1.34-.25-2.11 0-3.82 1.79-3.82 4 0 .49.08.96.23 1.4C2.38 9.55 1.5 10.92 1.5 12.5c0 1.5.8 2.8 1.99 3.53-.03.2-.04.4-.04.6 0 2.21 1.71 4 3.82 4 .47 0 .92-.09 1.34-.25.57 1.27 1.86 2.19 3.39 2.19s2.82-.92 3.38-2.19c.42.16.87.25 1.34.25 2.11 0 3.82-1.79 3.82-4 0-.2-.01-.4-.04-.6 1.19-.73 1.99-2.03 1.99-3.53zm-6.13-3.98l-5.6 8.4-3.3-3.3 1.4-1.4 1.6 1.6 4.2-6.3 1.7 1z'/></svg>"
# a long post shrinks its text (down to 30px) until its card fits above the footer; only then does the fit check fail the post
TXFIT = """()=>{const v=document.querySelector('.vis.tw'),x=document.getElementById('tx'),t=document.getElementById('t');if(!v||!x||!t)return;
let s=parseFloat(getComputedStyle(x).fontSize);const room=()=>1150-(t.getBoundingClientRect().bottom+50);
while(v.getBoundingClientRect().height>room()&&s>30){s-=1;x.style.fontSize=s+'px';}}"""
CENTER = """()=>{const t=document.getElementById('t'),v=document.querySelector('.vis');if(!t||!v)return;
const s=document.querySelector('.site');const top=t.getBoundingClientRect().bottom+50,bot=s?1150:1170,h=v.getBoundingClientRect().height;
const y=Math.max(top,top+(bot-top-h)/2);v.style.top=y+'px';if(s)s.style.top=(y+h+22)+'px';}"""
FIT = """(id)=>{const e=document.getElementById(id);if(!e)return true;const max=+e.dataset.max;let s=parseFloat(getComputedStyle(e).fontSize);
while(e.getBoundingClientRect().height>max&&s>44){s-=2;e.style.fontSize=s+'px';}return e.getBoundingClientRect().height<=max;}"""


def acc(text, phrases):
    t = html.escape(text)
    for p in phrases or []:
        t = re.sub(re.escape(html.escape(p)), lambda m: f"<em>{m.group(0)}</em>", t, count=1, flags=re.I)
    return t


def uri(folder, name):
    p = folder / name
    if not p.exists(): raise FileNotFoundError(f"asset missing: {name}")
    return p.as_uri()


def foot():
    return f"<div class='foot'><i></i><img src='{(H/'avatar.png').as_uri()}'><i></i></div>"


def doc(inner):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='bg'></div>{GRAIN}{inner}</body></html>"


def floor(n):
    """Guide: live counts are a floor. 23840 -> 23,800+, 10018147 -> 10M+"""
    n = int(n)
    if n >= 1_000_000: return f"{n // 1_000_000}M+"
    if n >= 10_000: return f"{n // 100 * 100:,}+"
    if n >= 1_000: return f"{n // 100 * 100:,}+"
    return f"{n}+" if n else "0"


def line_block(s, top=110, size=88, max_h=300):
    return (f"<div class='line' style='top:{top}px'><h2 id='t' data-max='{max_h}' style='font-size:{size}px;line-height:1.08'>"
            f"{acc(s['line'], s.get('accent'))}</h2></div>")


def cover(s, f):
    badges = "".join(f"<img src='{uri(f, b)}' style='width:190px;height:190px;border-radius:50%;object-fit:cover;border:5px solid #fff;"
                     f"box-shadow:0 14px 40px rgba(0,0,0,.5);margin-left:-34px;background:#fff'>" for b in s.get("badges", []))
    return doc(
        (f"<img src='{uri(f, s['image'])}' style='position:absolute;left:0;top:0;width:1080px;height:860px;object-fit:cover;object-position:{s.get('focus','50% 30%')}'>"
         if s.get("fit", "cover") == "cover" else  # a picture that carries text (a release card, a page top) is shown whole on a white card
         f"<div style='position:absolute;left:60px;top:40px;width:960px;height:760px;display:flex;align-items:center;justify-content:center'>"
         f"<div style='border-radius:26px;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.45);background:#fff'>"
         f"<img src='{uri(f, s['image'])}' style='display:block;max-width:960px;max-height:720px'></div></div>") +  # card is the picture's own shape
        (f"<div style='position:absolute;left:0;top:520px;width:1080px;height:360px;background:linear-gradient(180deg,rgba(20,26,58,0),{FRAME} 92%)'></div>" if s.get("fit", "cover") == "cover" else "") +
        f"<div style='position:absolute;right:56px;top:52px;display:flex'>{badges}</div>"
        f"<div style='position:absolute;left:60px;right:60px;top:842px;display:flex;align-items:center;gap:22px'><i style='flex:1;height:2px;background:rgba(255,255,255,.35)'></i>"
        f"<img src='{(H/'avatar.png').as_uri()}' style='width:70px;height:70px;border-radius:50%;border:3px solid #fff'><i style='flex:1;height:2px;background:rgba(255,255,255,.35)'></i></div>"
        f"<div style='position:absolute;left:44px;right:44px;top:940px;text-align:center'><h1 id='t' data-max='300' style='font-size:{s.get('size', 92)}px;line-height:1.05'>"
        f"{acc(s['headline'], s.get('accent'))}</h1></div>"
        f"<div style='position:absolute;left:0;right:0;bottom:46px;text-align:center;font-family:Anton;font-size:30px;letter-spacing:2px'>SWIPE FOR MORE <span style='background:{ACCENT};color:{FRAME};padding:0 10px;border-radius:6px'>&#9656;</span></div>")


def tweet(s, f):
    t = s["tweet"]
    tx = html.escape(t["text"], quote=False)  # apostrophes stay plain; '&#x27;' was read as a hashtag on 8 Dec
    tx = re.sub(r"(?<![\w&])(@\w+|#[A-Za-z]\w*)", r"<b>\1</b>", tx)
    img = f"<img class='im' src='{uri(f, t['image'])}'>" if t.get("image") else ""
    meta = f"<div class='mt'><span>{html.escape(t.get('date', ''))}</span>" + (f"<span><b>{floor(t['likes'])}</b> likes</span>" if t.get("likes") else "") + \
           (f"<span><b>{floor(t['views'])}</b> views</span>" if t.get("views") else "") + "</div>"
    top = s.get("vis_top", 430)
    return doc(line_block(s) +
               f"<div class='vis tw' style='top:{top}px'><div class='hd'><img class='av' src='{uri(f, t['avatar'])}'><div><div class='nm'>{html.escape(t['name'])}"
               f"{VERIFIED if t.get('verified') else ''}</div><div class='hn'>@{html.escape(t['handle'])}</div></div><div class='x'>&#120143;</div></div>"
               f"<div class='tx' id='tx' style='font-size:{s.get('text_size', 42)}px'>{tx}</div>{img}{meta}</div>" + foot())


def receipt_slide(s, f, shot):
    top = s.get("vis_top", 400)
    return doc(line_block(s) + f"<div class='vis rc' style='top:{top}px'><img src='{shot.as_uri()}'></div>"
               f"<div class='site' style='top:{1180}px'>{html.escape(s.get('site', ''))}</div>" + foot())


def photo(s, f):
    top = s.get("vis_top", 420)
    cr = f"<div class='site' style='top:1180px'>{html.escape(s['credit'])}</div>" if s.get("credit") else ""
    return doc(line_block(s) + f"<div class='vis' style='top:{top}px;height:{1150 - top}px'><img src='{uri(f, s['image'])}' "
               f"style='width:100%;height:100%;object-fit:cover;object-position:{s.get('focus','50% 30%')}'></div>{cr}" + foot())


def follow(s, f):
    # Ayo 2026-12-09: no more FOLLOW FOR MORE; the last slide says who he is (his LinkedIn headline), option 2 of the samples
    return doc(f"<div style='position:absolute;left:0;right:0;top:330px;text-align:center'><img src='{(H/'avatar.png').as_uri()}' style='width:220px;height:220px;border-radius:50%;border:6px solid #fff'>"
               f"<h1 style='font-size:100px;line-height:1.08;margin:50px 90px 0'>I AUTOMATE THE <em>MANUAL WORK</em> IN SMALL BUSINESSES</h1>"
               f"<div style='display:inline-block;margin-top:44px;background:{ACCENT};color:{FRAME};font-weight:800;font-size:42px;padding:22px 70px;border-radius:999px'>@ayo_deshina</div></div>")


def build(folder):
    folder = pathlib.Path(folder).resolve(); spec = json.loads((folder / "spec.json").read_text())
    out = folder / "out"; out.mkdir(exist_ok=True)
    for old in out.glob("*.jpg"): old.unlink()
    why, n = [], len(spec["slides"])
    if not 2 <= n <= 10: why.append(f"{n} slides: Instagram takes 2 to 10")
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel=os.environ.get("CHROME_CHANNEL", "chrome"))  # the GitHub runner has Chrome installed, not Playwright's own
        except Exception: b = p.chromium.launch()
        for i, s in enumerate(spec["slides"], 1):
            label = f"slide {i} ({s['type']})"
            try:
                if s["type"] == "cover" and str(s.get("image", "")).startswith("page:"):
                    shot, how = page_top(b, s["image"][5:], folder / "cover-page.jpg")
                    if not shot: why.append(f"{label}: no page picture ({how})"); continue
                    s["image"], s["fit"] = "cover-page.jpg", "contain"
                if s["type"] == "receipt":
                    shot, hit = page_receipt(b, s["url"], s["target"], out / f"r{i}.png")
                    if not shot: why.append(f"{label}: the sentence was not found on {s['url']}"); continue
                    s["_hit"] = hit; d = receipt_slide(s, folder, shot)
                else:
                    d = {"cover": cover, "tweet": tweet, "photo": photo, "follow": follow}[s["type"]](s, folder)
            except FileNotFoundError as e:
                why.append(f"{label}: {e}"); continue
            hf = out / f"{i:02d}.html"; hf.write_text(d)
            g = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2); g.goto(hf.as_uri())
            g.evaluate("document.fonts.ready"); g.wait_for_timeout(300)
            g.evaluate(TXFIT); g.evaluate(CENTER)
            if not g.evaluate("document.fonts.check('40px Anton')"): why.append(f"{label}: Anton font missing")
            if not g.evaluate(FIT, "t"): why.append(f"{label}: headline does not fit")
            over = g.evaluate("""()=>{const v=document.querySelector('.vis');if(!v)return 0;const r=v.getBoundingClientRect();return Math.max(0,r.bottom-1160)}""")
            if over > 0: why.append(f"{label}: the card runs {int(over)}px into the footer")
            site = g.evaluate("()=>{const s=document.querySelector('.site');return s?s.getBoundingClientRect().bottom:0}")
            if site > 1190: why.append(f"{label}: the source label sits on the footer")
            clash = g.evaluate("""()=>{const t=document.getElementById('t'),v=document.querySelector('.vis');if(!t||!v)return 0;return Math.max(0,t.getBoundingClientRect().bottom+24-v.getBoundingClientRect().top)}""")
            if clash > 0: why.append(f"{label}: the line overlaps the picture by {int(clash)}px")
            g.screenshot(path=str(out / f"{i:02d}.jpg"), type="jpeg", quality=95); g.close(); hf.unlink()
        b.close()
    rep = {"id": spec["id"], "ok": not why, "slides": n, "why": why,
           "receipts": [s.get("_hit") for s in spec["slides"] if s["type"] == "receipt"]}
    (out / "report.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    build(sys.argv[1])
