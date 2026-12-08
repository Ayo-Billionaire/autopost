"""Draw every card the scheduler is waiting for. Cards hold text that is already public on X and Threads."""
import json,subprocess,sys,urllib.request,pathlib,time
H=pathlib.Path(__file__).resolve().parent;O=H/"out";O.mkdir(exist_ok=True);U="https://noqode-scheduler.noqodepro.workers.dev"
def get(p): return json.load(urllib.request.urlopen(urllib.request.Request(U+p,headers={"User-Agent":"autocards"}),timeout=60))
def load_drafts():
    f=H.parent/"out/drafts.json"
    return json.loads(f.read_text()) if f.exists() else []
load=lambda n,d:json.loads((O/n).read_text()) if (O/n).exists() else d
plan=get("/meta/plan");rep=load("report.json",[]);seen=load("seen.json",{})
# Ayo 2026-12-08 ("go on everything"): a spec news.py itself refused (ok false, not held) used to sit forever, because the builder only
# saw need.json and look refusals. It now goes back on need.json with the reason ("fix"), at most 2 rewrites, then it stays held.
fixes=load("fixes.json",{});redo=[]
# Ayo 2026-12-01: a carousel the second look called bad left the post with no picture, so it skipped Instagram, Facebook and LinkedIn.
# Now a bad carousel is redrawn once as the plain colour card, the look checks it again, and the post still goes out everywhere.
# Ayo 2026-12-02 (angry, the 8am Claude news went out as a colour card): NEWS and other proof posts are ALWAYS carousels.
# A refused carousel is redrawn once as a SAFE carousel (text cover + sentences + follow, no screenshots). Only a refused
# safe carousel falls back to the colour card, and the scheduler then flags it as a problem.
for x in plan:
    r=next((r for r in rep if r["id"]==x["id"] and r.get("text")==x["text"]),None)
    if not r: continue
    bad=str(seen.get(x["id"],"")).startswith("bad")
    if x.get("lane")=="news" and not r.get("news"):
        # drawn the old way before 8 Dec and still waiting for a picture (the plan only lists posts with none taken): move it to news.py
        rep=[q for q in rep if q is not r]; seen.pop(x["id"],None); continue
    if r.get("news"):
        if any(str(w).startswith("news.py crashed") for w in r.get("why") or []): rep=[q for q in rep if q is not r]; continue  # a crash is retried, never final
        if r.get("held") and not (H/"news"/x["id"]/"hold.json").exists(): rep=[q for q in rep if q is not r]; continue  # hold lifted: build again
        sp=H/"news"/x["id"]/"spec.json"
        import hashlib as _h  # git checkout resets file times, so the spec's own fingerprint decides
        if sp.exists() and _h.sha1(sp.read_bytes()).hexdigest()!=r.get("spec"):
            rep=[q for q in rep if q is not r]; seen.pop(x["id"],None)  # the builder rewrote it: draw again
            if not r.get("ok") and not r.get("held"): fixes[x["id"]]=fixes.get(x["id"],0)+1
        elif not r.get("ok") and not r.get("held") and fixes.get(x["id"],0)<2: redo.append((x,r))
        continue  # Ayo 2026-12-08: a news carousel the look refused is held; never redrawn as text or a colour card
    if x.get("proof") and r.get("fallback") and not r.get("safe") and not r.get("images"):
        # drawn as the colour card under the old 1 Dec rule: redraw it as a carousel now (a refusal then gives the safe one)
        rep=[q for q in rep if q is not r]; seen.pop(x["id"],None)
    elif len(r.get("images") or [])>1 and bad and not r.get("safe") and not r.get("fallback"):
        rep=[q for q in rep if q is not r]; seen.pop(x["id"],None); x["safe"]=True
    elif len(r.get("images") or [])>1 and bad and r.get("safe") and not r.get("fallback"):
        rep=[q for q in rep if q is not r]; seen.pop(x["id"],None); x["fallback"]=True; x.pop("proof",None)
todo=[x for x in plan if not any(r["id"]==x["id"] and r.get("text")==x["text"] for r in rep)]
# Ayo 2026-12-08 ("This is beautiful ... make sure it never default from this new style"; "fix the gap"): every NEWS post is drawn by
# news.py from cards/news/<id>/spec.json, written per story by the Claude routine "News carousel builder" from in/facts. No spec yet =
# not drawn yet (listed in out/need.json for the builder). hold.json = the builder found no honest carousel: no picture, so Instagram
# skips it and Facebook / LinkedIn post the text (X and Threads are not affected). Never the old wave carousel, safe redraw or colour card.
import hashlib
NEWS=H/"news";need=[];drafts={d["id"]:d for d in load_drafts()}
# Ayo 2026-12-08 ("how do we make sure the carousel style dont change"): the look of news.py is locked (style_lock.py). If it
# changed without Ayo's approval, no news carousel is drawn: every news post is held with the reason, never drawn in a changed style.
try:
    sys.path.insert(0,str(H)); import style_lock as _sl; LOCKWHY=_sl.check()
except Exception as e: LOCKWHY="style lock could not run: "+str(e)[:120]
if LOCKWHY: print("NEWS HELD:",LOCKWHY)
for x in [x for x in todo if x.get("lane")=="news"]:
    f=NEWS/x["id"];row=None
    if LOCKWHY:
        row={"id":x["id"],"ok":False,"news":True,"held":True,"why":[LOCKWHY]}
    elif (f/"hold.json").exists():
        row={"id":x["id"],"ok":False,"news":True,"held":True,"why":[json.loads((f/"hold.json").read_text()).get("why","held by the builder")]}
    elif (f/"spec.json").exists():
        try:
            sys.path.insert(0,str(H)); import news as _news
            res=_news.build(f)
        except Exception as e: res={"ok":False,"why":["news.py crashed: "+str(e)[:160]],"slides":0}
        imgs=[]
        if res["ok"]:
            for i,j in enumerate(sorted((f/"out").glob("[0-9][0-9].jpg")),1):
                n=f"{x['id']}-{i}.jpg";(O/n).write_bytes(j.read_bytes());imgs.append(n)
        row={"id":x["id"],"ok":bool(res["ok"] and len(imgs)>1),"news":True,"spec":hashlib.sha1((f/"spec.json").read_bytes()).hexdigest(),"slides":res.get("slides"),"images":imgs,"why":res.get("why"),"cover":"news.py"}
    else:
        u=(drafts.get(x["id"]) or {}).get("url") or ""
        fk=("in/facts/"+hashlib.sha1(u.encode()).hexdigest()[:10]) if u else None
        if u and not (H.parent/fk/"facts.json").exists():  # written days ago, its page has left in/news.json: gather the proof now
            try:
                sys.path.insert(0,str(H)); import facts as _facts
                _facts.gather({"url":u,"title":x["text"].split("\n")[0][:140],"by":"","kind":"news"})
            except Exception as e: print("facts for",x["id"],"failed",str(e)[:120])
        need.append({"id":x["id"],"text":x["text"],"url":u,"facts":fk if fk and (H.parent/fk/"facts.json").exists() else None})
    if row:
        row.update(text=x["text"],at=int(time.time()));rep=[q for q in rep if q["id"]!=x["id"]]+[row];seen.pop(x["id"],None)
for x,r in redo:
    u=(drafts.get(x["id"]) or {}).get("url") or "";fk=("in/facts/"+hashlib.sha1(u.encode()).hexdigest()[:10]) if u else None
    need.append({"id":x["id"],"text":x["text"],"url":u,"facts":fk if fk and (H.parent/fk/"facts.json").exists() else None,
                 "fix":"news.py refused your spec: "+"; ".join(map(str,r.get("why") or []))[:300]+". Rewrite cards/news/"+x["id"]+"/spec.json to fix it, or write hold.json."})
(O/"fixes.json").write_text(json.dumps({k:v for k,v in fixes.items() if any(p["id"]==k for p in plan)},indent=1))
oldneed=load("need.json",None)
if oldneed!=need: (O/"need.json").write_text(json.dumps(need,indent=1,ensure_ascii=False))  # rewritten only on change: the push starts the builder
todo=[x for x in todo if x.get("lane")!="news"]
if todo:
    # Ayo 2026-11-29: posts with a source page (news, builder) get a proof carousel; the source link lives in the writer's out/drafts.json
    urls={d["id"]:d.get("url") for d in load_drafts()}
    # no source page: the post still gets its one wave picture (every X/Threads post also goes to Instagram, Ayo 29 Nov)
    jobs=[{**x,"mode":"proof","url":urls[x["id"]]} if x.get("proof") and urls.get(x["id"]) else {**x,"mode":"single"} for x in todo]
    # a story the radar found on X or a big Instagram page: draw the real post and the real replies as cards (no page screenshot)
    try:
        rd={s["url"]:s for s in json.loads((H.parent/"in/radar.json").read_text())["stories"]}
        for j in jobs:
            s=rd.get(j.get("url"))
            if not s or j.get("fallback"): continue
            ig=s.get("source")=="instagram"
            j["mode"]="proof"; j["social"]={"name":s["by"],"handle":s.get("handle") or s["by"],"avatar":s.get("avatar"),"text":s["text"],
                "meta":f'{s["likes"]:,} likes'+(" on Instagram" if ig else " on X"),"media":(s.get("media") or [None])[0],
                "where":(f'{s["by"]} on Instagram' if ig else f'@{s.get("handle")} on X'),
                "replies":[{"name":r["name"],"handle":r["user"],"avatar":r.get("avatar"),"text":r["text"],"meta":f'{r["likes"]:,} likes'} for r in s.get("top_replies",[])[:2]]}
    except Exception as e: print("radar join skip",str(e)[:80])
    # Ayo 2026-11-29 ("what I wanted was for the AI news to have the format of nate herk"): one-picture posts go back to the
    # rotating 5-colour card (render.py + card.html); only proof posts (news, tool pages, radar stories) are wave carousels
    single=[j for j in jobs if j["mode"]=="single"];proof=[j for j in jobs if j["mode"]!="single"]
    col=load("colour.json",{"n":0})
    for j in single: j["colour"]=col["n"];col["n"]+=1
    (O/"colour.json").write_text(json.dumps(col))
    import shutil;shutil.rmtree(H/"new",ignore_errors=True);(H/"new").mkdir()
    reps=[]
    if proof:
        (H/"todo.json").write_text(json.dumps(proof))
        subprocess.run([sys.executable,str(H/"carousel.py"),str(H/"todo.json"),str(H/"new")],check=False)
        if (H/"new/report.json").exists(): reps+=json.loads((H/"new/report.json").read_text())
    if single:
        (H/"todo.json").write_text(json.dumps(single))
        subprocess.run([sys.executable,str(H/"render.py"),str(H/"todo.json"),str(H/"new")],check=False)
        if (H/"new/report.json").exists(): reps+=json.loads((H/"new/report.json").read_text())
    for r in reps:
        t=next(x for x in todo if x["id"]==r["id"]);r.update(text=t["text"],at=int(time.time()),**({"fallback":True} if t.get("fallback") else {}),**({"safe":True} if t.get("safe") else {}));rep=[x for x in rep if x["id"]!=r["id"]]+[r];seen.pop(r["id"],None)
        if r["ok"]:
            for n in r.get("images") or [f"{r['id']}.jpg"]: (O/n).write_bytes((H/f"new/{n}").read_bytes())
# Ayo 2026-12-01: Instagram gets every card and carousel as a Reel with an Instagram library song (cards: 0 views, Reels: some).
# Every drawn row still planned gets <id>-reel.mp4 + a song id; the scheduler fetches it for Instagram only.
plan_ids={x["id"] for x in plan}
try:
    sys.path.insert(0,str(H)); import reel as _reel
    songs=json.loads((H/"music.json").read_text()); mc=load("music_n.json",{"n":0})
    for r in rep:
        if not r.get("ok") or r["id"] not in plan_ids or r.get("reel"): continue
        files=[O/n for n in (r.get("images") or [f"{r['id']}.jpg"])]
        if not all(f.exists() for f in files): continue
        res=_reel.build(O,r["id"],files)
        if res["ok"]:
            song=songs[mc["n"]%len(songs)]; mc["n"]+=1
            r.update(reel=res["reel"],reel_sheet=res["sheet"],reel_s=res["seconds"],audio_id=song["audio_id"],song=f'{song["artist"]} - {song["title"]}')
            seen.pop(r["id"],None)  # the second look must open the Reel's frames too before the scheduler takes it (pictures already booked stay)
        else: print("reel refused",r["id"],res["why"])
    (O/"music_n.json").write_text(json.dumps(mc))
    # Ayo 2026-12-08: Facebook gets the same Reel WITH sound (its API cannot attach a library song): <id>-reel-fb.mp4 with one of our
    # own MusicGen beds (cards/music) built in. Also made for Reels drawn before today. No Facebook copy = Facebook gets the pictures.
    beds=sorted((H/"music").glob("*.mp3"))
    try: booked_ids={b["id"] for b in get("/meta/status").get("booked",[])}  # posts already booked need their Facebook copy too
    except Exception: booked_ids=set()
    for r in rep:
        if not beds or not r.get("reel") or r.get("reel_fb") or (r["id"] not in plan_ids and r["id"] not in booked_ids) or not (O/r["reel"]).exists(): continue
        bed=beds[sum(r["id"].encode())%len(beds)]
        res=_reel.fb_mix(O,r["id"],bed)
        if res["ok"]: r.update(reel_fb=res["reel_fb"],fb_music=bed.stem)
        else: print("facebook reel refused",r["id"],res["why"])
except Exception as e: print("reel step error",str(e)[:200])
for r in [x for x in rep if time.time()-x["at"]>21*86400]:
    for n in (r.get("images") or [f"{r['id']}.jpg"])+[r.get("reel"),r.get("reel_sheet"),r.get("reel_fb")]:
        if n: (O/n).unlink(missing_ok=True)
rep=[x for x in rep if time.time()-x["at"]<=21*86400]
(O/"report.json").write_text(json.dumps(rep,indent=1,ensure_ascii=False))
(O/"seen.json").write_text(json.dumps({k:v for k,v in seen.items() if any(r["id"]==k for r in rep)},indent=1))
s=get("/meta/status");bad=[r["id"] for r in rep if r["ok"] and r["id"] not in seen and time.time()-r["at"]>30*3600]
START=1795824000 # 28 Nov 2026 00:00 UTC: until then few bookings are normal, the lane is new
# Ayo 2026-11-29: a picture shortage is a warning (LinkedIn and Facebook still post the text), not a failed job; real problems still fail it
# Ayo 2026-12-03: a slot that already went out wrong is emailed once by the scheduler's slot read-back (slotAudit). Re-failing
# this job on it every 3 hours for 26 hours hid real drawing failures behind the same red mark, so it is a warning here.
warn=[p for p in s["problems"] if "picture ready" in p or " missed " in p]
prob=[p for p in s["problems"] if not (p.startswith("only") and time.time()<START) and p not in warn]+([f"{len(bad)} card(s) drawn over 30 hours ago and nobody looked: {bad[:3]}"] if bad and s["on"] else [])
(O/"alert.json").write_text(json.dumps(prob));print("plan",len(plan),"drawn",len(todo),"problems",prob,"warnings",warn)
