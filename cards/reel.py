"""Turn an approved card or carousel into an Instagram Reel (Ayo 2026-12-01: "instead of posting cards to instagram, we can add
music so it turns into a reel so we get more views. the cards/carousel are still the same but we attach instagram background music").
INSTAGRAM ONLY: Facebook, LinkedIn, X and Threads keep the cards (Ayo: "is instagram the same as facebook to you?").

The slides are not changed. Each 1080x1350 slide sits in the middle of a 1080x1920 frame; the band above takes the colour of the
slide's top edge and the band below the colour of its bottom edge (a blurred copy left grey smudges, Ayo's rule: look at every frame).
One card = 7 s. A carousel = 4 s a slide (the follow slide 2.5 s) with a 0.4 s fade between slides.
The file carries a silent sound track; the scheduler attaches an Instagram library song by its audio_id when it posts.
It also writes <id>-reel-sheet.jpg (one frame a second) so the second look can check the video, not only the pictures.
Usage: python3 reel.py <out dir> <id> <slide1.jpg> [slide2.jpg ...]  ->  prints JSON {reel, sheet, seconds, ok, why}
"""
import json, subprocess, sys, pathlib

W, H, CW, CH, FPS, FADE = 1080, 1920, 1080, 1350, 30, 0.4


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-400:])
    return r.stdout


def edge(path, side):
    """Average colour of the slide's top or bottom 6 rows, as RRGGBB."""
    crop = f"crop=iw:6:0:0" if side == "top" else "crop=iw:6:0:ih-6"
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"scale={CW}:{CH},{crop},scale=1:1:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout[:3]
    return "".join(f"{b:02x}" for b in raw) if len(raw) == 3 else "eef1fa"


def build(out, rid, slides):
    out = pathlib.Path(out); reel = out / f"{rid}-reel.mp4"; sheet = out / f"{rid}-reel-sheet.jpg"
    n = len(slides)
    durs = [7.0] if n == 1 else [4.0] * (n - 1) + [2.5]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for s, d in zip(slides, durs): cmd += ["-loop", "1", "-t", f"{d + (FADE if n > 1 else 0):.2f}", "-i", str(s)]
    cmd += ["-f", "lavfi", "-t", f"{sum(durs) + 1:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    f = []
    for i, sl in enumerate(slides):  # bands in the slide's own edge colours, the sharp slide in the middle, untouched
        top, bot = edge(sl, "top"), edge(sl, "bottom")
        y = (H - CH) // 2
        f.append(f"[{i}:v]scale={CW}:{CH}:flags=lanczos,setsar=1,pad={W}:{H}:0:{y}:color=0x{top},"
                 f"drawbox=x=0:y={y + CH}:w={W}:h={H - y - CH}:color=0x{bot}:t=fill,fps={FPS},format=yuv420p[v{i}]")
    last, t = "v0", durs[0]
    for i in range(1, n):  # fade from one slide to the next
        f.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={t:.2f}[x{i}]"); last, t = f"x{i}", t + durs[i]
    cmd += ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-map", f"{n}:a", "-t", f"{sum(durs):.2f}",
            # Ayo 2026-12-02 "increase the picture quality": a 0.4 Mbps upload came back from Instagram as 720p at 0.2 Mbps.
            # Now a fixed 6 Mbps upload (padded, still pictures compress to almost nothing), a keyframe every second, 48 kHz sound.
            "-c:v", "libx264", "-preset", "slow", "-tune", "stillimage", "-profile:v", "high", "-b:v", "6M", "-minrate", "6M",
            "-maxrate", "6M", "-bufsize", "12M", "-x264-params", "nal-hrd=cbr:force-cfr=1:keyint=30:min-keyint=30", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(reel)]
    run(cmd)
    # one frame a second, tiled, for the second look (Ayo's rule: look at the video, not only the stills)
    cols = 4; frames = int(sum(durs)); rows = (frames + cols - 1) // cols
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(reel), "-vf", f"fps=1,scale=270:480,tile={cols}x{rows}", "-frames:v", "1", "-q:v", "4", str(sheet)])
    # check what Instagram needs before anyone trusts the file
    p = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(reel)]))
    v = next(s for s in p["streams"] if s["codec_type"] == "video"); a = [s for s in p["streams"] if s["codec_type"] == "audio"]
    secs, size = float(p["format"]["duration"]), int(p["format"]["size"])
    why = [w for w, bad in [("not 1080x1920", (v["width"], v["height"]) != (W, H)), ("not h264", v["codec_name"] != "h264"),
                            ("no sound track", not a), ("shorter than 3 s", secs < 3), ("longer than 90 s", secs > 90),
                            ("over 50 MB", size > 50e6), ("under the 5 Mbps upload target", size * 8 / max(secs, 1) < 5e6)] if bad]
    return {"reel": reel.name, "sheet": sheet.name, "seconds": round(secs, 2), "bytes": size, "ok": not why, "why": why}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2], sys.argv[3:])))


def fb_mix(out, rid, track):
    """Ayo 2026-12-08 ("the same reel goes to facebook" + "why has the facebook reel no sound?"): Facebook's Reels API has no library
    song field, so Facebook gets <id>-reel-fb.mp4: the same pictures, with one of our own music beds (cards/music/*.mp3, made with
    MusicGen on Ayo's Mac, so no licence) built into the sound. Loops the bed, fades in 0.5 s and out 1.5 s, evens the loudness to about
    -16 LUFS. The video stream is copied, never re-encoded. Returns {reel_fb, ok, why}."""
    out = pathlib.Path(out); src = out / f"{rid}-reel.mp4"; dst = out / f"{rid}-reel-fb.mp4"
    if not src.exists(): return {"ok": False, "why": ["no Instagram reel to copy"]}
    secs = float(json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", str(src)]))["format"]["duration"])
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-stream_loop", "-1", "-i", str(track),
         "-filter_complex", f"[1:a]atrim=0:{secs:.2f},asetpts=N/SR/TB,afade=t=in:d=0.5,afade=t=out:st={max(secs - 1.5, 0):.2f}:d=1.5,"
                            "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-t", f"{secs:.2f}",
         "-movflags", "+faststart", str(dst)])
    # the check must be able to fail: the file has to carry real sound, not the silent track
    vol = subprocess.run(["ffmpeg", "-i", str(dst), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((float(l.split(":")[1].split()[0]) for l in vol.splitlines() if "mean_volume" in l), -99.0)
    if mean < -35: dst.unlink(missing_ok=True); return {"ok": False, "why": [f"Facebook reel came out silent (mean {mean} dB)"]}
    return {"ok": True, "reel_fb": dst.name, "mean_db": mean, "why": []}
