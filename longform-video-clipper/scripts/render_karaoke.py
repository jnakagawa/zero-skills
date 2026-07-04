#!/usr/bin/env python3
"""Word-synced (karaoke) caption overlays. Reads aligned words [[onset,word]...],
groups into short lines, and renders one PNG per word-state (that word lit green).
Also emits the per-word display windows for the compositor. Static bumper PNG too."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
# --- BRAND (override via env vars; defaults are placeholders) ---
def _rgb(v,d):
    try: return tuple(int(x) for x in v.split(",")) if v else d
    except Exception: return d
GREEN=_rgb(os.environ.get("BRAND_ACCENT"),(60,200,75))   # accent = current-word highlight color
WHITE=(255,255,255); MUTE=(150,150,150)
FONTS=os.environ.get("BRAND_FONT_DIR","brand/fonts")     # dir with Inter-Bold/SemiBold/Regular.ttf
WORDMARK=os.environ.get("BRAND_WORDMARK","brand/wordmark-white.png")  # white PNG, transparent bg
HANDLE=os.environ.get("BRAND_HANDLE","@handle")
def F(n,s): return ImageFont.truetype(f"{FONTS}/Inter-{n}.ttf", s)

outdir=sys.argv[1]; cfg=json.load(open(sys.argv[2])); aligned=json.load(open(sys.argv[3]))
os.makedirs(outdir, exist_ok=True)
CLIP_DUR=float(sys.argv[4])

def ctext(d,y,t,font,fill,sp=0):
    if sp:
        tot=sum(d.textlength(c,font=font)+sp for c in t)-sp; x=W/2-tot/2
        for c in t: d.text((x,y),c,font=font,fill=fill); x+=d.textlength(c,font=font)+sp
    else: d.text((W/2-d.textlength(t,font=font)/2,y),t,font=font,fill=fill)

# static bumpers
ov=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(ov)
ctext(d,96,cfg["speaker"].upper()+"  ·  "+cfg["company"].upper(),F("SemiBold",26),GREEN+(255,),sp=3)
ctext(d,150,cfg["head1"],F("Bold",64),WHITE+(255,))
ctext(d,230,cfg["head2"],F("Bold",64),WHITE+(255,))
if os.path.exists(WORDMARK):
    wm=Image.open(WORDMARK).convert("RGBA"); ww=150
    wm=wm.resize((ww,int(wm.height*ww/wm.width))); a=wm.split()[3].point(lambda v:int(v*0.9)); wm.putalpha(a)
    ov.alpha_composite(wm,((W-ww)//2,1838))
ctext(d,1890,HANDLE,F("Regular",22),MUTE+(230,))
ov.save(f"{outdir}/static.png")

# group words into lines (<=4 words, break after sentence punctuation)
words=[(float(t),w) for t,w in aligned]
lines=[]; cur=[]
for i,(t,w) in enumerate(words):
    cur.append((i,t,w))
    ends_sent=w.endswith(('.','!','?'))
    if len(cur)>=4 or ends_sent:
        if len(cur)>=2 or ends_sent: lines.append(cur); cur=[]
if cur: lines.append(cur)

FONT=F("Bold",64); CH=300
def render_line(line, hot_idx):
    img=Image.new("RGBA",(W,CH),(0,0,0,0)); dd=ImageDraw.Draw(img)
    # wrap to <=2 rows within 980px
    rows=[[]]; wsum=0
    for (gi,t,w) in line:
        wl=dd.textlength(w+" ",font=FONT)
        if wsum+wl>980 and rows[-1]: rows.append([]); wsum=0
        rows[-1].append((gi,w)); wsum+=wl
    lh=80; y0=(CH-lh*len(rows))//2
    for ri,row in enumerate(rows):
        rw=sum(dd.textlength(w+" ",font=FONT) for _,w in row)-dd.textlength(" ",font=FONT)
        x=(W-rw)/2; y=y0+ri*lh
        for gi,w in row:
            col=GREEN if gi==hot_idx else WHITE
            for ox in range(-5,6):
                for oy in range(-5,6):
                    if ox*ox+oy*oy<=25: dd.text((x+ox,y+oy),w,font=FONT,fill=(0,0,0,255))
            dd.text((x,y),w,font=FONT,fill=col+(255,))
            x+=dd.textlength(w+" ",font=FONT)
    return img

# emit windows: for each word, show its line with that word hot, during [onset, next_onset]
windows=[]; k=0
for li,line in enumerate(lines):
    for j,(gi,t,w) in enumerate(line):
        start=t
        end=(line[j+1][1] if j+1<len(line) else (lines[li+1][0][1] if li+1<len(lines) else CLIP_DUR))
        img=render_line(line, gi); fn=f"cap_{k:03d}.png"; img.save(f"{outdir}/{fn}")
        windows.append({"png":fn,"start":round(start,3),"end":round(max(end,start+0.08),3)})
        k+=1
json.dump(windows, open(f"{outdir}/windows.json","w"))
print(f"{outdir}: static + {k} word-states, {len(lines)} lines")
