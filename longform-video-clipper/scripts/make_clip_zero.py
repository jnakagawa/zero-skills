#!/usr/bin/env python3
"""ZERO-ONLY clip pipeline — no yt-dlp, no local whisper. Sources the video AND the
word-level transcript from Zero capabilities, then renders locally (ffmpeg + Pillow).

This is the "needs Zero" variant: you must be authenticated with the Zero CLI
(`zero auth whoami`) and have a funded wallet. The two paid capabilities:

  * TRANSCRIPT (word-level timing): HookFindr Video Transcription  (~$0.05)
      slug: hookfindr-video-transcription-7eabe575   uid: cap_4K3dzhGOZ47KXNRyyYtTL
  * DOWNLOAD (mp4): StableTube YouTube Video Downloader            (~$0.20)
      slug: stabletube-youtube-video-downloader-edae78f6  uid: cap_saSXSDLBZdyAIpdZyzIqL

Both are cached per video URL, so N clips from one talk pay for transcript+download ONCE.

NOTE ON HARDCODED SLUGS: Zero capabilities/prices churn. If a call 404s or a better option
appears, re-discover with `zero search "video transcription word-level timestamps"` /
`zero search "youtube video download mp4"` and update the constants below (or set the
ZERO_TRANSCRIBE_CAP / ZERO_DOWNLOAD_CAP env vars). HookFindr may return YouTube's *native*
auto-captions (slightly word-scrambled); align_words.py tolerates it, but its Whisper
fallback (for caption-less sources) is cleaner.

Usage — same judgment args as make_clip.py, but --url instead of --raw:
  python3 make_clip_zero.py --url "https://www.youtube.com/watch?v=ID" \
    --id c1 --slug my_clip --in 389 --out 404 --crop 388:388:36:654 \
    --speaker "Jane Doe" --company "ACME" --head1 "Hook" --head2 "line" \
    --clean "corrected transcript of what's said in [in,out]"
"""
import argparse, json, os, subprocess, time, urllib.parse
from PIL import Image

TRANSCRIBE_URL = "https://api.hookfindr.com/api/x402/transcribe"
TRANSCRIBE_CAP = os.environ.get("ZERO_TRANSCRIBE_CAP", "cap_4K3dzhGOZ47KXNRyyYtTL")
DOWNLOAD_URL   = "https://stabletube.dev/api/download"
DOWNLOAD_CAP   = os.environ.get("ZERO_DOWNLOAD_CAP", "cap_saSXSDLBZdyAIpdZyzIqL")

def zfetch(url, body=None, cap=None, maxpay="0.30", timeout="300", method=None):
    cmd=["zero","fetch","--json",url,"--max-pay",maxpay,"--timeout",timeout]
    if cap: cmd+=["--capability",cap]
    if method: cmd+=["-X",method]
    if body is not None: cmd+=["-d",json.dumps(body),"-H","Content-Type: application/json"]
    r=subprocess.run(cmd,capture_output=True,text=True)
    try: return json.loads(r.stdout, strict=False)
    except Exception: return {"ok":False,"raw":r.stdout[:300],"err":r.stderr[:300]}

def vid_key(url):
    q=urllib.parse.urlparse(url); v=urllib.parse.parse_qs(q.query).get("v",[None])[0]
    return v or q.path.rsplit("/",1)[-1] or "video"

def get_transcript(url, cache):
    if os.path.exists(cache): return json.load(open(cache))
    d=zfetch(TRANSCRIBE_URL, body={"url":url}, cap=TRANSCRIBE_CAP, maxpay="0.10")
    if not d.get("ok"): raise SystemExit(f"transcript failed: {d.get('body') or d}")
    words=d["body"]["words"]  # [{start,end,word}] absolute video time
    json.dump(words, open(cache,"w")); return words

def get_video(url, cache):
    if os.path.exists(cache): return cache
    sub=zfetch(DOWNLOAD_URL, body={"type":"stabletube.download","url":url,"quality":"1080p",
        "tier":"tube-1gb","format":"mp4"}, cap=DOWNLOAD_CAP, maxpay="0.30")
    job=(sub.get("body") or {}).get("jobId")
    if not job: raise SystemExit(f"download submit failed: {sub.get('body') or sub}")
    for _ in range(60):
        p=zfetch(f"{DOWNLOAD_URL.rsplit('/',1)[0]}/downloads/{job}", cap=DOWNLOAD_CAP,
                 maxpay="0.01", timeout="60")  # poll is wallet-signed (SIWX), free
        b=p.get("body") if isinstance(p.get("body"),dict) else {}
        if b.get("status")=="complete":
            subprocess.run(["curl","-sS","-m","300","-o",cache,b["downloadUrl"]]); return cache
        time.sleep(5)
    raise SystemExit("download timed out")

def main():
    ap=argparse.ArgumentParser()
    for a in ["url","id","speaker","company","head1","head2","slug","clean","crop"]:
        ap.add_argument("--"+a, required=True)
    ap.add_argument("--in", dest="tin", required=True, type=float)
    ap.add_argument("--out", dest="tout", required=True, type=float)
    ap.add_argument("--out-dir", default="out"); ap.add_argument("--work", default="work")
    A=ap.parse_args(); cid=A.id; D=A.work; here=os.path.dirname(os.path.abspath(__file__))
    os.makedirs(D,exist_ok=True); os.makedirs(A.out_dir,exist_ok=True)
    key=vid_key(A.url)

    # --- ZERO steps (cached per video) ---
    words=get_transcript(A.url, f"{D}/{key}_hookfindr.json")
    raw  =get_video(A.url,     f"{D}/{key}_src.mp4")

    # --- local render ---
    ws=sorted([w for w in words if A.tin<=w["start"]<=A.tout], key=lambda w:w["start"])
    kar=[[round(w["start"]-A.tin,3), round(w["end"]-A.tin,3), w["word"]] for w in ws]
    json.dump(kar, open(f"{D}/{cid}_karaoke.json","w"))
    subprocess.run(["python3",f"{here}/align_words.py",f"{D}/{cid}_karaoke.json",A.clean,f"{D}/{cid}_aligned.json"])

    trim=f"{D}/{cid}_trim.mp4"
    subprocess.run(["ffmpeg","-y","-ss",str(A.tin),"-to",str(A.tout),"-i",raw,
        "-c:v","libx264","-crf","18","-c:a","aac","-b:a","192k",trim],stderr=subprocess.DEVNULL)
    real=float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",trim],
        capture_output=True,text=True).stdout.strip())

    cfg={"speaker":A.speaker,"company":A.company,"head1":A.head1,"head2":A.head2,"cues":[]}
    json.dump(cfg,open(f"{D}/cfg_{cid}.json","w")); ov=f"{D}/ov_{cid}"
    subprocess.run(["python3",f"{here}/render_karaoke.py",ov,f"{D}/cfg_{cid}.json",f"{D}/{cid}_aligned.json",f"{real:.2f}"])

    Image.new("RGBA",(1080,300),(0,0,0,0)).save(f"{ov}/cap_blank.png")
    wins=sorted(json.load(open(f"{ov}/windows.json")),key=lambda w:w["start"]); tl=[];t=0.0
    for w in wins:
        if w["start"]>t+0.02: tl.append(("cap_blank.png",w["start"]-t))
        tl.append((w["png"],max(w["end"]-w["start"],0.05))); t=w["end"]
    if t<real: tl.append(("cap_blank.png",real-t))
    open(f"{ov}/caplist.txt","w").write("".join(f"file '{p}'\nduration {d:.3f}\n" for p,d in tl)+f"file '{tl[-1][0]}'\n")
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i","caplist.txt","-vf","fps=30,format=yuva420p",
        "-c:v","libvpx-vp9","-pix_fmt","yuva420p","-t",f"{real:.2f}","captrack.webm"],cwd=ov,stderr=subprocess.DEVNULL)

    out=f"{A.out_dir}/{A.slug}.mp4"
    fg=(f"color=c=0x0a0a0a:s=1080x1920:r=30[bg];[0:v]crop={A.crop},scale=1080:1080:flags=lanczos,"
        f"fps=30,setpts=PTS-STARTPTS[sq];[bg][sq]overlay=0:420:shortest=1[b0];[b0][1:v]overlay=0:0[b1];[b1][2:v]overlay=0:1500[v]")
    r=subprocess.run(["ffmpeg","-y","-i",trim,"-i",f"{ov}/static.png","-i",f"{ov}/captrack.webm",
        "-filter_complex",fg,"-map","[v]","-map","0:a","-c:v","libx264","-crf","20","-preset","medium",
        "-pix_fmt","yuv420p","-r","30","-c:a","aac","-b:a","192k",
        "-af","loudnorm=I=-16:TP=-1.5:LRA=11","-movflags","+faststart","-t",f"{real:.2f}",out],
        stderr=open(f"{D}/_ff{cid}.log","w"))
    print(json.dumps({"id":cid,"exit":r.returncode,"dur":round(real,1),"words":len(kar),
                      "out":out,"zero_capabilities":["hookfindr-video-transcription","stabletube-youtube-video-downloader"]}))

if __name__=="__main__": main()
