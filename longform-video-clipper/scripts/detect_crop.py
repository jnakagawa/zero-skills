#!/usr/bin/env python3
"""Systematically find a clean square crop of the moving speaker window inside a
broadcast frame. The speaker video MOVES across frames; the graphic border/tint is
STATIC. We locate the high-motion, low-cool-tint region and return the largest safe
square inside it. Usage: detect_crop.py <video.mp4> [--half left|right|full]"""
import subprocess, sys, os, json, tempfile
from PIL import Image
import numpy as np

video = sys.argv[1]
half = "left"
if "--half" in sys.argv: half = sys.argv[sys.argv.index("--half")+1]

# sample frames across the clip
dur = float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
    "-of","csv=p=0",video], capture_output=True, text=True).stdout.strip())
tmp = tempfile.mkdtemp()
ts = [dur*f for f in (0.2,0.4,0.6,0.8)]
frames=[]
for i,t in enumerate(ts):
    p=f"{tmp}/f{i}.png"
    subprocess.run(["ffmpeg","-y","-ss",f"{t:.2f}","-i",video,"-frames:v","1",p],
                   stderr=subprocess.DEVNULL)
    frames.append(np.asarray(Image.open(p).convert("RGB")).astype(int))
stack=np.stack(frames); H,W,_=frames[0].shape
motion=stack.std(axis=0).mean(axis=2)
mean=stack.mean(axis=0)
cool=(mean[:,:,1]+mean[:,:,2])/2-mean[:,:,0]     # teal/green glow

# restrict to a horizontal half if the speaker inset is on one side
x0,x1 = (0,W//2) if half=="left" else (W//2,W) if half=="right" else (0,W)
MOT, TINT = 6.0, 10.0
# 1) horizontal extent of the moving inset (columns with sustained motion)
colmask = (motion[:, x0:x1]>MOT).sum(axis=0)
cx_idx = np.where(colmask > colmask.max()*0.3)[0] + x0
rx0, rx1 = int(cx_idx.min()), int(cx_idx.max())
# 2) per-row tint + motion within that x-range
row_cool = cool[:, rx0:rx1].mean(axis=1)
row_mot  = motion[:, rx0:rx1].mean(axis=1)
clean_row = row_cool < TINT          # rows free of the green/teal glow
# 3) contiguous runs of clean rows; pick the run with the most motion (the speaker window)
runs=[]; s=None
for y in range(len(clean_row)):
    if clean_row[y] and s is None: s=y
    elif not clean_row[y] and s is not None: runs.append((s,y)); s=None
if s is not None: runs.append((s,len(clean_row)))
def run_score(r): return row_mot[r[0]:r[1]].sum()
ry0,ry1 = max(runs, key=run_score)
# safety margin inward (esp. top, to clear any glow fringe)
ry0+=12; ry1-=8; rx0+=8; rx1-=8
bw, bh = rx1-rx0, ry1-ry0
side = min(bw, bh)
# center the square in the clean box (bias slightly up to keep head)
cx=(rx0+rx1)//2; cy=(ry0+ry1)//2
sx=max(rx0, cx-side//2); sy=max(ry0, cy-side//2)
side = min(side, W-sx, H-sy)
side -= side%2
side,sx,sy=int(side),int(sx),int(sy)
out={"crop":f"{side}:{side}:{sx}:{sy}","side":side,"box":[int(rx0),int(ry0),int(rx1),int(ry1)]}
print(json.dumps(out))
