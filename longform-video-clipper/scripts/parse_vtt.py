import re, sys
def parse(path):
    lines=open(path).read().splitlines()
    out=[]; last=""
    curts=None
    for ln in lines:
        m=re.match(r'(\d{2}:\d{2}:\d{2})\.\d{3} -->', ln)
        if m: curts=m.group(1); continue
        # strip inline word timestamps + tags
        t=re.sub(r'<[^>]+>','',ln).strip()
        if not t or t==last: continue
        # skip pure-dup rolling lines
        if out and t in out[-1][1]: continue
        out.append((curts,t)); last=t
    # collapse to ~ per 20s
    return out
rows=parse(sys.argv[1])
# write compact: one line per ~15s block
blocks={}
for ts,t in rows:
    if not ts: continue
    h,m,s=map(int,ts.split(':')); tot=h*3600+m*60+s
    key=tot//15
    blocks.setdefault(key,[]).append(t)
outp=sys.argv[2]
with open(outp,'w') as f:
    for key in sorted(blocks):
        sec=key*15; hh=sec//3600; mm=(sec%3600)//60; ss=sec%60
        text=' '.join(dict.fromkeys(blocks[key]))  # dedupe within block
        f.write(f"[{hh}:{mm:02d}:{ss:02d}] {text}\n")
print(f"{outp}: {len(blocks)} blocks from {len(rows)} lines")
