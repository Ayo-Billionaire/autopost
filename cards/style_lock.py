"""Style lock for the news carousel (Ayo 2026-12-08: "This is beautiful ... how can we make sure it never default from this new
style" and "how do we make sure the carousel style dont change and it is consistent?").

The look lives in news.py: the palette, the CSS, the fit scripts and the slide templates (cover, tweet, receipt, photo, follow,
footer, line block), plus the two font files and Ayo's round photo. This file fingerprints exactly those pieces. run.py calls
check() before drawing any news carousel: if the fingerprint differs from style_lock.json, NO news carousel is drawn (the posts are
held, never drawn in a changed style) and the reason names the pieces that changed. Fixes to news.py that do not touch the look
(proof gathering, crop logic, error handling) do not change the fingerprint.

Changing the look on purpose: only with Ayo's own words approving the new look, then
  python3 style_lock.py approve "<Ayo's words, date>"
which records the new fingerprint, the approval and which pieces changed.
  python3 style_lock.py check      -> exit 0 locked and matching, exit 1 changed
"""
import hashlib, inspect, json, pathlib, sys, time

H = pathlib.Path(__file__).resolve().parent
LOCK = H / "style_lock.json"
TEMPLATES = ("acc", "foot", "doc", "line_block", "cover", "tweet", "receipt_slide", "photo", "follow")
CONSTS = ("INK", "FRAME", "ACCENT", "PALE", "CSS", "TXFIT", "CENTER", "FIT")
FILES = ("fonts/Anton-Regular.ttf", "fonts/Inter.ttf", "avatar.png")


def pieces():
    sys.path.insert(0, str(H)); import news
    out = {}
    # the CSS embeds the fonts' absolute file path; the folder differs on the Mac and in GitHub Actions, so it is cut out first
    norm = lambda t: t.replace(H.as_uri(), "<cards>").replace(str(H), "<cards>")
    for c in CONSTS: out["const:" + c] = hashlib.sha256(norm(str(getattr(news, c))).encode()).hexdigest()
    for t in TEMPLATES: out["template:" + t] = hashlib.sha256(inspect.getsource(getattr(news, t)).encode()).hexdigest()
    for f in FILES: out["file:" + f] = hashlib.sha256((H / f).read_bytes()).hexdigest()
    return out


def fingerprint(p=None):
    p = p or pieces()
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()


def check():
    """None when the look matches the approved lock, else a one line reason naming what changed."""
    if not LOCK.exists(): return "style lock missing (cards/style_lock.json)"
    lock, now = json.loads(LOCK.read_text()), pieces()
    if fingerprint(now) == lock["fingerprint"]: return None
    changed = sorted(k for k in set(now) | set(lock["pieces"]) if now.get(k) != lock["pieces"].get(k))
    return "style lock: the news carousel look changed without Ayo's approval (" + ", ".join(changed) + ")"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "approve":
        if len(sys.argv) < 3 or len(sys.argv[2].split()) < 3: sys.exit("approve needs Ayo's own words and the date")
        old = json.loads(LOCK.read_text()) if LOCK.exists() else {"pieces": {}, "history": []}
        now = pieces()
        changed = sorted(k for k in set(now) | set(old["pieces"]) if now.get(k) != old["pieces"].get(k))
        hist = old.get("history", []) + [{"at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "approval": sys.argv[2], "changed": changed}]
        LOCK.write_text(json.dumps({"fingerprint": fingerprint(now), "pieces": now, "history": hist}, indent=1))
        print("locked", fingerprint(now)[:12], "changed:", changed or "first lock")
    else:
        why = check(); print(why or "style lock OK: the news carousel look matches the approved one"); sys.exit(1 if why else 0)
