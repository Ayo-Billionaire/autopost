#!/usr/bin/env python3
"""Daily Instagram numbers for @ayo_deshina, split by post type (Muse plan, Ayo 11 Dec 2026).

Writes, in metrics/instagram/:
  daily.jsonl    one line per day: followers, views, reach, profile visits, contact button taps, accounts engaged, interactions
  posts.json     every post from the last 28 days with its numbers and its post type
  summary.json   last 7 and last 28 days by post type (pain, fix, story, news, old), plus the account totals

Post type comes from matching the caption to out/drafts.json (short or long text). Anything older than the
11 Dec owner plan, or not found, is "old". Hand posts are "hand".
Instagram does not give profile visits, follows or link taps per Reel (API error #100 for REELS), so those
are account level per day only. Calendly link taps in the bio are not exposed by the API at all.
Read only: this script never posts, edits or deletes anything.
"""
import datetime as dt, json, os, re, statistics, sys, urllib.parse, urllib.request
from pathlib import Path

G = "https://graph.facebook.com/v23.0"
TOK, UID = os.environ["META_PAGE_TOKEN"], os.environ["META_IG_USER_ID"]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "metrics/instagram")
DRAFTS = Path(sys.argv[2] if len(sys.argv) > 2 else "out/drafts.json")
OWNER = {"pain", "fix", "story", "news"}
PLAN_START = "2026-12-11"


def get(path, **p):
    p["access_token"] = TOK
    url = f"{G}/{path}?{urllib.parse.urlencode(p)}"
    for attempt in range(3):
        try:
            return json.load(urllib.request.urlopen(url, timeout=40))
        except urllib.error.HTTPError as e:
            msg = json.load(e).get("error", {}).get("message", "")
            if attempt == 2 or e.code < 500:
                return {"error": msg[:200]}


def key(t):
    t = re.sub(r"#\w+", "", t or "")
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()[:80]


def lanes():
    m = {}
    try:
        for d in json.loads(DRAFTS.read_text()):
            for f in ("text", "long"):
                if d.get(f):
                    m[key(d[f])] = (d.get("lane") or "old", d.get("id"))
    except Exception as e:
        print("drafts not read:", e)
    return m


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    day_end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_start = day_end - dt.timedelta(days=1)

    acct = get(UID, fields="followers_count,follows_count,media_count")

    def one_day(start):
        tot = get(f"{UID}/insights", metric="views,reach,profile_views,profile_links_taps,accounts_engaged,total_interactions",
                  period="day", metric_type="total_value", since=int(start.timestamp()), until=int((start + dt.timedelta(days=1)).timestamp()))
        r = {"date": start.date().isoformat()}
        for d in tot.get("data", []):
            r[d["name"]] = (d.get("total_value") or {}).get("value")
        if "error" in tot:
            r["error"] = tot["error"]
        return r

    daily = OUT / "daily.jsonl"
    rows = [json.loads(l) for l in daily.read_text().splitlines() if l.strip()] if daily.exists() else []
    have = {r["date"] for r in rows}
    for back in range(28, 1, -1):   # first run fills the last 28 days of account numbers (followers only known from today)
        s = day_start - dt.timedelta(days=back - 1)
        if s.date().isoformat() not in have:
            rows.append(one_day(s))
    day = one_day(day_start)
    day.update({"followers": acct.get("followers_count"), "media_count": acct.get("media_count")})
    rows = [r for r in rows if r.get("date") != day["date"]] + [day]
    rows.sort(key=lambda r: r["date"])
    daily.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("day", day)

    lm, since = lanes(), (now - dt.timedelta(days=28)).isoformat()
    posts, d = [], get(f"{UID}/media", fields="id,caption,media_product_type,timestamp,permalink,like_count,comments_count", limit=50)
    while True:
        batch = d.get("data", [])
        posts += [p for p in batch if p["timestamp"] >= since]
        nxt = d.get("paging", {}).get("next")
        if not nxt or (batch and batch[-1]["timestamp"] < since):
            break
        d = json.load(urllib.request.urlopen(nxt, timeout=40))
    for p in posts:
        ins = get(f"{p['id']}/insights", metric="views,reach,saved,shares,total_interactions")
        p["insights"] = {x["name"]: x["values"][0]["value"] for x in ins.get("data", [])}
        hit = lm.get(key(p.get("caption")))
        lane, wid = hit if hit else (None, None)
        if p["timestamp"][:10] < PLAN_START:
            lane = "old"   # before the owner plan every post, news included, was the developer era
        elif lane not in OWNER:
            lane = "hand" if not hit else "old"
        p["lane"], p["draft_id"] = lane, wid
        p["caption"] = (p.get("caption") or "")[:300]
    (OUT / "posts.json").write_text(json.dumps(sorted(posts, key=lambda p: p["timestamp"], reverse=True), indent=1))

    def block(days):
        cut = (now - dt.timedelta(days=days)).isoformat()
        out = {}
        for p in [p for p in posts if p["timestamp"] >= cut]:
            out.setdefault(p["lane"], []).append(p)
        res = {}
        for lane, ps in out.items():
            v = [p["insights"].get("views", 0) for p in ps]
            res[lane] = {"posts": len(ps), "median_views": statistics.median(v), "views": sum(v),
                         "reach": sum(p["insights"].get("reach", 0) for p in ps),
                         "likes": sum(p.get("like_count", 0) for p in ps), "comments": sum(p.get("comments_count", 0) for p in ps),
                         "saves": sum(p["insights"].get("saved", 0) for p in ps), "shares": sum(p["insights"].get("shares", 0) for p in ps)}
        span = [r for r in rows if r["date"] >= (now - dt.timedelta(days=days)).date().isoformat()]
        acc = {k: sum(r.get(k) or 0 for r in span) for k in ("profile_views", "profile_links_taps", "views", "reach")}
        f = [r["followers"] for r in span if r.get("followers") is not None]
        acc["followers_now"], acc["follower_change"], acc["days_logged"] = (f[-1] if f else None), (f[-1] - f[0] if len(f) > 1 else None), len(span)
        return {"by_post_type": res, "account": acc}

    summary = {"at": now.isoformat(timespec="seconds"), "last_7_days": block(7), "last_28_days": block(28),
               "notes": ["profile visits, follows and link taps are account level per day; Instagram gives none per Reel",
                         "profile_links_taps counts contact buttons only, not the Calendly link in the bio",
                         "follower change starts from the first day logged (11 Dec 2026)"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary["last_7_days"], indent=1)[:1500])


if __name__ == "__main__":
    main()
