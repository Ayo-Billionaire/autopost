"""AI news radar (Ayo 2026-11-29: "the meta check and twitterapi"). Runs in the feed job, never on the Mac.
1. X (TwitterAPI.io, paid by Ayo, $0.15 per 1,000 tweets read): the last day of posts from the big AI accounts, replies left out,
   kept only with real traction; the top replies under the best ones (for proof slides).
2. Instagram (Meta Business Discovery, free): what the big AI pages (Nate Herk's page and others) posted in the last 2 days, with likes.
3. Score: traction, how many big pages covered the same story, and whether a small business owner can use it. Top 5 go to in/radar.json,
   which fetch.py adds to in/news.json for the writer. Everything here is already public.
Budget: X is read at most 4 times a day (hours 1, 7, 13, 19 UTC) and replies only for new stories, about 300 tweets a day (about 5 cents).
"""
import datetime, json, os, re, time, urllib.parse, urllib.request

NOW = datetime.datetime.now(datetime.timezone.utc)
X_KEY, IG_TOKEN, IG_ID = os.environ.get("TWITTERAPI_IO_KEY"), os.environ.get("META_PAGE_TOKEN"), os.environ.get("META_IG_USER_ID")
# Ayo 2026-11-29 ("can we have more? ... leaders in other platforms like claude"): every handle checked live before adding.
ACCOUNTS = ["OpenAI", "OpenAIDevs", "sama", "gdb", "kevinweil",                                   # OpenAI
            "AnthropicAI", "claudeai", "DarioAmodei", "mikeyk", "bcherny", "alexalbert__",         # Anthropic / Claude (Boris Cherny = Claude Code)
            "GoogleDeepMind", "GoogleAI", "geminiapp", "sundarpichai", "demishassabis", "OfficialLoganK",  # Google
            "satyanadella", "mustafasuleyman",                                                     # Microsoft
            "perplexity_ai", "AravSrinivas", "xai", "MistralAI", "AIatMeta", "karpathy",
            "elevenlabsio", "n8n_io", "make_hq", "zapier", "wadefoster", "cursor_ai", "Replit", "NotionHQ", "HubSpot",  # tools owners use
            "rowancheung", "mreflow", "MatthewBerman",                                             # AI news creators
            "nateherk", "nicksaraev", "liamottley_", "duncanrogoff"]                                                              # competitors (signal only)
PAGES = ["evolving.ai", "therundownai", "airesearches", "theaipage", "rowancheung", "godofprompt",     # big AI news pages
         "claudeai", "anthropicai", "chatgpt", "openai", "googlegemini",                            # official brands
         "theaiautomationsociety", "aiwithanushka", "liamottley", "nick_saraev", "duncanrogoff"]   # competitors (signal only)
SIGNAL_ONLY = {"theaiautomationsociety", "aiwithanushka", "liamottley", "nick_saraev", "duncanrogoff", "nateherk", "nicksaraev", "liamottley_"}  # never handed to the writer as a story
# YouTube (free channel feeds, Ayo 2026-11-29 "add youtube too"); every channel id checked live. Make.com has no YouTube channel we could confirm.
YT = {"Nate Herk": "UC2ojq-nuP8ceeHqiroeKhBA", "Nick Saraev": "UCbo-KbSjJDG6JWQ_MTZ_rNA", "Liam Ottley": "UCui4jxDaMb53Gdh-AZUTPAg",
      "Duncan Rogoff": "UC37JpWP5PxLSma2lh79HU9A", "Jono Catliff": "UCnzxPyNnn8jk4bHFk3JUBhA",
      "Jack Roberts": "UCxVxcTULO9cFU6SB9qVaisQ",                                                                       # competitors (signal only); Jack = @Itssssss_Jack, 308K, Ayo 29 Nov
      "Matthew Berman": "UCawZsQWqfGSbCI5yjkdVkTA", "Matt Wolfe": "UChpleBmo18P08aKCIgti38g", "AI Explained": "UCNJ1Ymd5yFuUPtn21xtRbbw",
      "TheAIGRID": "UCbY9xX3_jW5c2fjlZVBI4cg",                                                                          # AI news
      "Anthropic": "UCrDwWp7EBBv4NwvScIpBDOA", "OpenAI": "UCXZCJLdBC09xxGZ6gcdrc6A", "Google DeepMind": "UCP7jMXSY2xbc3KCAE0MHQ-A",
      "n8n": "UCiHVTkJtWSdc9N3h0nUGWLg", "Zapier": "UCEvsxF4Z12vwpwDUaU02yiA"}                                         # official
YT_SIGNAL = {"Nate Herk", "Nick Saraev", "Liam Ottley", "Duncan Rogoff", "Jono Catliff", "Jack Roberts"}
OWNER = re.compile(r"business|customer|invoice|email|inbox|calendar|booking|sales|lead|crm|automat|agent|workflow|assistant|spreadsheet|sheets|voice|phone|chatgpt|claude|gemini|copilot|n8n|zapier|make\.com", re.I)
NOISE = re.compile(r"politic|election|military|lawsuit|hiring|we.re hiring|job opening|podcast episode|live now|livestream|giveaway", re.I)
MIN_LIKES = 300
# Ayo 2026-11-29 ("do what is best"): the writer only turns a story into news when people can use something new, so the radar ranks
# launches first. Gossip, rumours and opinion pieces ("reportedly", "says", viral clips) never reach the writer. Tool and lab accounts
# get a lower likes floor, because a real n8n or Make launch rarely reaches 300 likes.
LAUNCH = re.compile(r"introduc|(just|today|we|officially|have|has) launch|launch(ed|ing|es) (today|now|a |an |our |the |in |for )|now available|now live|rolling out|roll(ed|s)? out|you can now|available (today|now|to)|just shipped|we.?re shipping|new feature|is here|out now|released|releasing|new in |beta|open to (all|everyone)|free (for|to) (all|everyone)|upgrade|update[ds]? (to|the|our)", re.I)
GOSSIP = re.compile(r"reportedly|rumou?r|says we|singularity|viral|going viral|beyond amazing|insane|leak|lawsuit|incident|hack|breach|stock|valuation|billion|data cent", re.I)
TOOL_ACCOUNTS = {"OpenAI", "OpenAIDevs", "AnthropicAI", "claudeai", "GoogleDeepMind", "GoogleAI", "geminiapp", "OfficialLoganK", "perplexity_ai", "xai",
                 "MistralAI", "AIatMeta", "elevenlabsio", "n8n_io", "make_hq", "zapier", "cursor_ai", "Replit", "NotionHQ", "HubSpot", "bcherny", "alexalbert__"}
TOOL_MIN_LIKES = 60
# Ayo 2026-12-08 ("Add the viral stories and not just the product release too"): the biggest AI stories of the day go to the writer as
# well, scored the Nate Herk way later by the carousel builder. Big traction only; roundups, compilations, politics and our competitors stay out.
VIRAL_MIN_LIKES, VIRAL_MIN_VIEWS = 5000, 1000000
ROUNDUP = re.compile(r"swipe|catch up|this week in|weekly|recap|biggest (ai|tech)? ?(and tech )?stories|ai news:|top \d+ ai|giveaway|follow (us|me)|link in bio", re.I)


def get(url, headers=None, t=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})}), timeout=t) as r:
        return json.loads(r.read())


def terms(t):
    return {w for w in re.findall(r"[a-z0-9][a-z0-9.\-]{3,}", t.lower()) if w not in {"this", "that", "with", "from", "your", "have", "just", "will", "they", "their", "what", "about", "into", "more", "than", "when", "here", "today", "https"}}


def x_posts():
    since = int((NOW - datetime.timedelta(hours=24)).timestamp())
    out, tweets = [], []
    for i in range(0, len(ACCOUNTS), 13):  # a search takes a limited query length: 13 accounts per search
        q = "(" + " OR ".join("from:" + a for a in ACCOUNTS[i:i + 13]) + f") -filter:replies since_time:{since}"
        tweets += get("https://api.twitterapi.io/twitter/tweet/advanced_search?" + urllib.parse.urlencode({"query": q, "queryType": "Top"}), {"X-API-Key": X_KEY}).get("tweets", [])
    for t in tweets:
        a0 = (t.get("author") or {}).get("userName")
        if (t.get("likeCount") or 0) < (TOOL_MIN_LIKES if a0 in TOOL_ACCOUNTS else MIN_LIKES) or NOISE.search(t.get("text", "")) or t.get("isReply"): continue
        a = t.get("author") or {}
        media = [m.get("media_url_https") for m in ((t.get("extendedEntities") or {}).get("media") or []) if m.get("media_url_https")]
        out.append({"id": t["id"], "url": f"https://x.com/{a.get('userName')}/status/{t['id']}", "by": a.get("name") or a.get("userName"), "handle": a.get("userName"),
                    "avatar": (a.get("profilePicture") or "").replace("_normal", "_400x400"), "verified": bool(a.get("isBlueVerified")),
                    "text": re.sub(r"\s*https://t\.co/\S+$", "", t.get("text", "")).strip(), "at": t.get("createdAt"), "likes": t.get("likeCount", 0),
                    "replies_n": t.get("replyCount", 0), "views": t.get("viewCount", 0), "media": media[:4]})
    return out


def replies(tid):
    r = get("https://api.twitterapi.io/twitter/tweet/replies?" + urllib.parse.urlencode({"tweetId": tid}), {"X-API-Key": X_KEY})
    best = []
    for t in r.get("tweets", []):
        text = re.sub(r"^(@\w+\s*)+", "", t.get("text", "")).strip()
        if len(text) < 25 or NOISE.search(text) or re.search(r"https?://", text) or (t.get("likeCount") or 0) < 3 or t.get("lang") not in ("en", None): continue
        a = t.get("author") or {}
        best.append({"user": a.get("userName"), "name": a.get("name"), "avatar": (a.get("profilePicture") or "").replace("_normal", "_400x400"),
                     "verified": bool(a.get("isBlueVerified")), "text": text[:280], "likes": t.get("likeCount", 0), "at": t.get("createdAt")})
    return sorted(best, key=lambda x: -x["likes"])[:3]


def ig_pages():
    out = []
    for h in PAGES:
        try:
            f = f"business_discovery.username({h}){{followers_count,media.limit(12){{like_count,comments_count,permalink,timestamp,caption,media_type,media_url}}}}"
            r = get(f"https://graph.facebook.com/v23.0/{IG_ID}?fields={urllib.parse.quote(f)}&access_token={IG_TOKEN}")
            for m in r["business_discovery"]["media"]["data"]:
                age = NOW - datetime.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
                if age.total_seconds() < 48 * 3600:
                    out.append({"page": h, "likes": m.get("like_count", 0), "comments": m.get("comments_count", 0), "url": m["permalink"], "caption": (m.get("caption") or "")[:600], "at": m["timestamp"], "media": m.get("media_url")})
        except Exception as e:
            print("ig skip", h, str(e)[:80])
    return out


def yt_videos():
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "m": "http://search.yahoo.com/mrss/", "y": "http://www.youtube.com/xml/schemas/2015"}
    out = []
    for name, cid in YT.items():
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                root = ET.fromstring(r.read())
            for e in root.findall("a:entry", ns)[:6]:
                at = e.find("a:published", ns).text
                if (NOW - datetime.datetime.fromisoformat(at)).total_seconds() > 48 * 3600: continue
                g = e.find("m:group", ns); st = g.find("m:community/m:statistics", ns); th = g.find("m:thumbnail", ns)
                out.append({"page": name, "likes": int(st.get("views", 0)) if st is not None else 0, "url": e.find("a:link", ns).get("href"),
                            "caption": (e.find("a:title", ns).text + ". " + ((g.find("m:description", ns).text or "")[:400])), "at": at,
                            "media": th.get("url") if th is not None else None, "youtube": True})
        except Exception as ex:
            print("yt skip", name, str(ex)[:60])
    return out


def main():
    try: old = json.load(open("in/radar.json"))
    except Exception: old = {"stories": [], "ig": [], "x_at": None}
    stories = {s["id"]: s for s in old.get("stories", []) if (NOW - datetime.datetime.fromisoformat(s["seen"])).total_seconds() < 4 * 86400}
    ig = (ig_pages() if IG_TOKEN and IG_ID else [x for x in old.get("ig", []) if not x.get("youtube")]) + yt_videos()
    ran_x = False
    if X_KEY and (NOW.hour in (1, 7, 13, 19) or not old.get("x_at") or os.environ.get("FORCE_X")):
        try:
            for p in x_posts():
                s = stories.get(p["id"], {"seen": NOW.isoformat()}); s.update(p); stories[p["id"]] = s
            ran_x = True
        except Exception as e:
            print("x error", str(e)[:120])
    # big Instagram stories are candidates too (a story the big pages carry with 5,000+ likes); source = the page's post
    for m in ig:
        if m.get("youtube") and (m["page"] in YT_SIGNAL or m["likes"] < 20000): continue   # YouTube: views, not likes; 20,000+ views from news or official channels
        if m["likes"] >= 5000 and len(m["caption"]) > 80 and m["page"] not in SIGNAL_ONLY:
            sid = ("yt:" if m.get("youtube") else "ig:") + m["url"]; s = stories.get(sid, {"seen": NOW.isoformat()})
            s.update({"id": sid, "url": m["url"], "by": m["page"], "page": m["page"], "text": m["caption"], "at": m["at"],
                      # a YouTube view is worth about a tenth of a like
                      "likes": m["likes"] // 10 if m.get("youtube") else m["likes"], "views": m["likes"] if m.get("youtube") else None,
                      "replies_n": m.get("comments", 0), "source": "youtube" if m.get("youtube") else "instagram", "media": [m["media"]] if m.get("media") else []}); stories[sid] = s
    for s in stories.values():
        tt = terms(s["text"])
        s["pages"] = sorted({m["page"] for m in ig if len(tt & terms(m["caption"])) >= 4 and m["page"] != s.get("page")})
        s["score"] = round(min(s["likes"], 50000) / 2000 + min(s.get("replies_n", 0), 3000) / 300 + 3 * len(s["pages"]) + (8 if OWNER.search(s["text"]) else 0)
                           + (15 if LAUNCH.search(s["text"]) else 0) + (10 if (s.get("handle") or s.get("page")) in TOOL_ACCOUNTS | {"claudeai", "anthropicai", "chatgpt", "openai", "googlegemini", "Anthropic", "OpenAI", "Google DeepMind", "n8n", "Zapier"} else 0), 2)
        s["launch"] = bool(LAUNCH.search(s["text"])) and not GOSSIP.search(s["text"])
    # only launch stories go to the writer; the rest stay in radar.json as signal
    top = sorted([s for s in stories.values() if s["launch"] and (s.get("handle") or s.get("page")) not in SIGNAL_ONLY], key=lambda s: -s["score"])[:5]
    def viral_ok(s):
        if (s.get("handle") or s.get("page")) in SIGNAL_ONLY or s.get("source") == "youtube" or s["launch"]: return False
        if NOISE.search(s["text"]) or ROUNDUP.search(s["text"]) or len(re.sub(r"https?://\S+", "", s["text"]).strip()) < 80: return False  # a bare link is not a story
        if re.search(r"make\.com", s["text"], re.I): return False   # Ayo 2026-12-03: no Make.com news
        age = (NOW - datetime.datetime.fromisoformat(s["seen"])).total_seconds()
        return age < 2 * 86400 and (s["likes"] >= VIRAL_MIN_LIKES or (s.get("views") or 0) >= VIRAL_MIN_VIEWS)
    viral = sorted([s for s in stories.values() if viral_ok(s)], key=lambda s: -(min(s["likes"], 200000) + (s.get("views") or 0) / 200 + 4000 * len(s["pages"])))[:3]
    for s in viral: s["viral"] = True
    top = top + [s for s in viral if s not in top]
    if ran_x:
        for s in top:
            if "top_replies" not in s and not s["id"].startswith("ig:"):
                try: s["top_replies"] = replies(s["id"])
                except Exception as e: print("replies skip", s["id"], str(e)[:80]); s["top_replies"] = []
    json.dump({"at": NOW.isoformat(), "x_at": NOW.isoformat() if ran_x else old.get("x_at"), "stories": list(stories.values()), "top": [s["id"] for s in top],
               "ig": sorted(ig, key=lambda m: -m["likes"])[:30]}, open("in/radar.json", "w"), indent=0)
    print("radar:", len(stories), "x stories,", len(ig), "big page posts, top:", [(s["by"], s["likes"], s["score"], s["pages"]) for s in top])


if __name__ == "__main__":
    main()
