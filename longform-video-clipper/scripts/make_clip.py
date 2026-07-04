#!/usr/bin/env python3
"""End-to-end vertical-clip pipeline (one clip) for turning a long-form talk/podcast
segment into a captioned 9:16 social clip. Deterministic mechanics; the CALLER supplies
the judgment (in/out boundaries, corrected transcript text, hook). Reuses align_words.py
+ render_karaoke.py (same dir).

Pipeline: cut -> word-level whisper -> align clean text to onsets -> karaoke overlays ->
transparent caption track -> composite (square crop + top/bottom bumpers + captions).

Prereqs: ffmpeg (with libx264 + libvpx-vp9), whisper.cpp `whisper-cli`, python3 + Pillow.
Fonts + brand wordmark referenced by render_karaoke.py (see that file / SKILL.md).

Usage:
  python3 make_clip.py --id c1 --raw raw.mp4 --in 24.0 --out 62.5 \
    --crop 388:388:36:654 --speaker "Jane Doe" --company "ACME" \
    --head1 "The hook line" --head2 "second line" \
    --slug jane_hook --clean "full corrected transcript of what is said, verbatim-ish"

--crop is a ffmpeg crop=W:H:X:Y of the SPEAKER region in the source frame (square W==H).
Get it from crop_tool.html (open the reference frame, drag a box, copy the string), or
detect_crop.py. The crop is FIXED per source/talk — reuse the same string for every clip
from that source. Omit --out-dir to write ./out/<slug>.mp4."""
import argparse, json, os, subprocess
from PIL import Image

MODEL = os.environ.get("WHISPER_MODEL",
    os.path.expanduser("~/.cache/whisper/ggml-small.en.bin"))

def run(cmd, **kw): return subprocess.run(cmd, **kw)

def main():
    ap = argparse.ArgumentParser()
    for a in ["id","raw","speaker","company","head1","head2","slug","clean","crop"]:
        ap.add_argument("--"+a, required=True)
    ap.add_argument("--in", dest="tin", required=True, type=float)
    ap.add_argument("--out", dest="tout", required=True, type=float)
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--work", default="work")
    A = ap.parse_args()
    cid, D = A.id, A.work
    os.makedirs(D, exist_ok=True); os.makedirs(A.out_dir, exist_ok=True)
    trim = f"{D}/{cid}_trim.mp4"
    here = os.path.dirname(os.path.abspath(__file__))

    # 1) cut the complete-thought window (re-encode for frame accuracy)
    run(["ffmpeg","-y","-ss",str(A.tin),"-to",str(A.tout),"-i",A.raw,
         "-c:v","libx264","-crf","18","-c:a","aac","-b:a","192k",trim], stderr=subprocess.DEVNULL)
    real = float(run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",trim],
                     capture_output=True,text=True).stdout.strip())

    # 2) word-level whisper -> merged tokens (word, start)
    run(["ffmpeg","-y","-i",trim,"-ar","16000","-ac","1","-c:a","pcm_s16le",f"{D}/{cid}.wav"],
        stderr=subprocess.DEVNULL)
    run(["whisper-cli","-m",MODEL,"-f",f"{D}/{cid}.wav","-ml","1","-oj","-of",f"{D}/{cid}_words"],
        stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    d = json.load(open(f"{D}/{cid}_words.json"))
    toks=[(s['offsets']['from']/1000,s['offsets']['to']/1000,s['text']) for s in d['transcription'] if s['text'].strip()]
    words=[]
    for t0,t1,tx in toks:  # merge punctuation/subword continuations into previous word
        if not tx.startswith(' ') and words: words[-1][1]=t1; words[-1][2]+=tx.strip()
        else: words.append([t0,t1,tx.strip()])
    json.dump([[round(a,3),round(b,3),c] for a,b,c in words], open(f"{D}/{cid}_karaoke.json","w"))

    # 3) align the CLEAN (human-corrected) text to whisper onsets
    run(["python3",f"{here}/align_words.py",f"{D}/{cid}_karaoke.json",A.clean,f"{D}/{cid}_aligned.json"])

    # 4) render karaoke overlays (static bumpers + per-word-state caption PNGs)
    cfg={"speaker":A.speaker,"company":A.company,"head1":A.head1,"head2":A.head2,"cues":[]}
    json.dump(cfg, open(f"{D}/cfg_{cid}.json","w"))
    ovdir=f"{D}/ov_{cid}"
    run(["python3",f"{here}/render_karaoke.py",ovdir,f"{D}/cfg_{cid}.json",f"{D}/{cid}_aligned.json",f"{real:.2f}"])

    # 5) caption track (single transparent vp9 video = fast, one overlay)
    Image.new("RGBA",(1080,300),(0,0,0,0)).save(f"{ovdir}/cap_blank.png")
    wins=sorted(json.load(open(f"{ovdir}/windows.json")),key=lambda w:w["start"])
    tl=[]; t=0.0
    for w in wins:
        if w["start"]>t+0.02: tl.append(("cap_blank.png",w["start"]-t))
        tl.append((w["png"],max(w["end"]-w["start"],0.05))); t=w["end"]
    if t<real: tl.append(("cap_blank.png",real-t))
    with open(f"{ovdir}/caplist.txt","w") as f:
        for p,dd in tl: f.write(f"file '{p}'\nduration {dd:.3f}\n")
        f.write(f"file '{tl[-1][0]}'\n")
    run(["ffmpeg","-y","-f","concat","-safe","0","-i","caplist.txt","-vf","fps=30,format=yuva420p",
         "-c:v","libvpx-vp9","-pix_fmt","yuva420p","-t",f"{real:.2f}","captrack.webm"],
        cwd=ovdir, stderr=subprocess.DEVNULL)

    # 6) composite. setpts=PTS-STARTPTS + fps=30 => video frame exists at t=0 (no black frame-0).
    out=f"{A.out_dir}/{A.slug}.mp4"
    fg=(f"color=c=0x0a0a0a:s=1080x1920:r=30[bg];"
        f"[0:v]crop={A.crop},scale=1080:1080:flags=lanczos,fps=30,setpts=PTS-STARTPTS[sq];"
        f"[bg][sq]overlay=0:420:shortest=1[b0];[b0][1:v]overlay=0:0[b1];[b1][2:v]overlay=0:1500[v]")
    r=run(["ffmpeg","-y","-i",trim,"-i",f"{ovdir}/static.png","-i",f"{ovdir}/captrack.webm",
        "-filter_complex",fg,"-map","[v]","-map","0:a","-c:v","libx264","-crf","20","-preset","medium",
        "-pix_fmt","yuv420p","-r","30","-c:a","aac","-b:a","192k",
        "-af","loudnorm=I=-16:TP=-1.5:LRA=11","-movflags","+faststart","-t",f"{real:.2f}",out],
        stderr=open(f"{D}/_ff{cid}.log","w"))
    print(json.dumps({"id":cid,"exit":r.returncode,"dur":round(real,1),"words":len(words),"out":out}))

if __name__=="__main__": main()
