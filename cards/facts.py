"""Proof for every news page the writer may use (Ayo 2026-12-08: news carousels the Nate Herk way, automatically).
Runs in the feed job after fetch.py, because only the GitHub Action holds the TwitterAPI.io key. Everything saved is already public.
For each item in in/news.json without in/facts/<key>/facts.json:
  source: the X post itself (text, author, counts, media) or the page (title, text, og:image); linked: the page an X post links to
  reactions: the most liked posts about it in the last 3 days (TwitterAPI.io advanced search, Top), with avatars and first image
  quotes: for an X post, its most liked quote posts
Pictures are downloaded next to facts.json, so the carousel builder only picks file names. Cost: about 40 tweets read per new item
($0.006). Old folders (8 days) are removed.
"""
import datetime, hashlib, html, json, os, re, shutil, sys, urllib.parse, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent; F = ROOT / "in/facts"; F.mkdir(parents=True, exist_ok=True)
KEY = os.environ.get("TWITTERAPI_IO_KEY"); NOW = datetime.datetime.now(datetime.timezone.utc)
UA = {"User-Agent": "Mozilla/5.0 (compatible; news-carousel-facts)"}
STOP = set("the a an and or of to in on for with from by is are was were be been it its this that these those at as we our you your they their has have had will can now new just more most into about over than not but all also how what why who".split())


def get(url, t=30, **h):
    return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **h}), timeout=t).read(8000000)


def x(path, **q):
    return json.loads(get("https://api.twitterapi.io/twitter/" + path + "?" + urllib.parse.urlencode(q), **{"X-API-Key": KEY}))


def save(folder, url, name):
    """download a picture; returns the file name or None (too small, too big, not a picture)"""
    try:
        b = get(url, 40)
        if len(b) < 3000 or len(b) > 6000000: return None
        ext = ".png" if b[:4] == b"\x89PNG" else ".jpg" if b[:2] == b"\xff\xd8" else ".webp" if b[8:12] == b"WEBP" else None
        if not ext: return None
        (folder / (name + ext)).write_bytes(b); return name + ext
    except Exception:
        return None


def post(t, folder, tag):
    a = t.get("author") or {}
    media = [m.get("media_url_https") for m in ((t.get("extendedEntities") or {}).get("media") or []) if m.get("media_url_https")]
    video = any(m.get("type") in ("video", "animated_gif") for m in ((t.get("extendedEntities") or {}).get("media") or []))
    av = (a.get("profilePicture") or "").replace("_normal.", "_400x400.")
    return {"id": t.get("id"), "url": t.get("url") or f"https://x.com/{a.get('userName')}/status/{t.get('id')}",
            "name": a.get("name"), "handle": a.get("userName"), "verified": bool(a.get("isBlueVerified") or a.get("verifiedType")),
            "followers": a.get("followers"), "text": re.sub(r"\s*https://t\.co/\w+\s*$", "", t.get("text") or "").strip(),
            "date": t.get("createdAt"), "likes": t.get("likeCount"), "views": t.get("viewCount"), "replies": t.get("replyCount"),
            "has_video": video, "avatar": save(folder, av, f"{tag}-avatar") if av else None,
            "image": save(folder, media[0], f"{tag}-img") if media else None}


def page(url, folder):
    h = get(url).decode("utf8", "replace")
    og = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', h) or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', h)
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", h)
    body = re.sub(r"(?is)<(script|style|nav|header|footer|svg|noscript|form)[^>]*>.*?</\1>", " ", h)
    m = re.search(r"(?is)<(article|main)[^>]*>(.*?)</\1>", body); body = m.group(2) if m else body
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", body))).strip()
    return {"url": url, "title": html.unescape(title.group(1)).strip() if title else "", "text": text[:4000],
            "og_image": save(folder, urllib.parse.urljoin(url, html.unescape(og.group(1))), "page-og") if og else None}


def query(item):
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9.\-]{2,}", item.get("title", "")) if w.lower() not in STOP][:5]
    names = re.findall(r"\b(?:Claude Code|Claude|ChatGPT|OpenAI|Anthropic|Gemini|Codex|n8n|Zapier|Cursor|Perplexity|Grok|Llama|Mistral|ElevenLabs|Google|Meta|Microsoft)\b", item.get("title", "") + " " + item.get("by", ""))
    core = list(dict.fromkeys(names))[:2] or words[:2]
    rest = [w for w in words if w not in core][:2]
    q = " ".join(f'"{c}"' if " " in c else c for c in core + rest)
    since = (NOW - datetime.timedelta(days=3)).strftime("%Y-%m-%d")
    return f"{q} since:{since} -filter:replies lang:en"


def main():
    if not KEY: print("facts: no TwitterAPI key, skipped"); return
    for item in json.load(open(ROOT / "in/news.json")): gather(item)
    for d in F.iterdir():
        if d.is_dir() and NOW.timestamp() - d.stat().st_mtime > 8 * 86400: shutil.rmtree(d, ignore_errors=True)


def gather(item):
    """facts for one page; also called by cards/run.py for a planned news post whose page has left in/news.json"""
    if not KEY: return None
    if True:
        key = hashlib.sha1(item["url"].encode()).hexdigest()[:10]; folder = F / key
        if (folder / "facts.json").exists(): return folder
        folder.mkdir(exist_ok=True); out = {"key": key, "url": item["url"], "by": item.get("by"), "title": item.get("title"), "kind": item.get("kind"),
                                             "viral": bool(item.get("viral")), "at": NOW.isoformat(), "source": None, "reactions": [], "quotes": []}
        try:
            m = re.match(r"https://(?:x|twitter)\.com/\w+/status/(\d+)", item["url"])
            if m:
                t = (x("tweets", tweet_ids=m.group(1)).get("tweets") or [None])[0]
                if t:
                    out["source"] = {"type": "x", **post(t, folder, "src")}
                    # the page the post links to is usually the primary source (the receipt slide)
                    links = [u.get("expanded_url") for u in ((t.get("entities") or {}).get("urls") or []) if u.get("expanded_url")]
                    links = [u for u in links if not re.match(r"https?://(x|twitter)\.com/", u)]
                    if links:
                        try: out["linked"] = page(links[0], folder)
                        except Exception as e: out["linked"] = {"url": links[0], "error": str(e)[:120]}
                qs = sorted(x("tweet/quotes", tweetId=m.group(1)).get("tweets") or [], key=lambda t: -(t.get("likeCount") or 0))
                out["quotes"] = [post(t, folder, f"q{i}") for i, t in enumerate([t for t in qs if (t.get("likeCount") or 0) >= 20][:4])]
            elif item["url"].startswith("https://"):
                out["source"] = {"type": "page", **page(item["url"], folder)}
            q = query(item); out["query"] = q
            ts = x("tweet/advanced_search", queryType="Top", query=q).get("tweets") or []
            ts = [t for t in ts if (t.get("likeCount") or 0) >= 50 and t.get("id") != (out["source"] or {}).get("id")]
            out["reactions"] = [post(t, folder, f"r{i}") for i, t in enumerate(sorted(ts, key=lambda t: -(t.get("likeCount") or 0))[:6])]
        except Exception as e:
            out["error"] = str(e)[:200]; print("facts error", item["url"], out["error"])
        (folder / "facts.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        print("facts", key, item["url"][:70], "reactions", len(out["reactions"]), "quotes", len(out["quotes"]))
        return folder


if __name__ == "__main__":
    main()
