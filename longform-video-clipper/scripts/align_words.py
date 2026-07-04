import json, re, sys, difflib
# clean, readable transcript (corrected) - what to DISPLAY
clean = sys.argv[2] if len(sys.argv)>2 else open(sys.argv[1].replace('.json','.txt')).read()
whisper = json.load(open(sys.argv[1]))   # [[start,end,word],...]
def norm(w): return re.sub(r'[^a-z0-9]','',w.lower())
cwords = clean.split()
wwords = [w[2] for w in whisper]
wtimes = [w[0] for w in whisper]
cn=[norm(w) for w in cwords]; wn=[norm(w) for w in wwords]
sm=difflib.SequenceMatcher(None, cn, wn, autojunk=False)
times=[None]*len(cwords)
for a,b,size in sm.get_matching_blocks():
    for k in range(size):
        times[a+k]=wtimes[b+k]
# interpolate missing (unmatched clean words)
known=[(i,t) for i,t in enumerate(times) if t is not None]
for i in range(len(times)):
    if times[i] is None:
        prev=[k for k,_ in known if k<i]; nxt=[k for k,_ in known if k>i]
        if prev and nxt:
            p=prev[-1]; n=nxt[0]; times[i]=times[p]+(times[n]-times[p])*(i-p)/(n-p)
        elif prev: times[i]=times[prev[-1]]+0.25
        elif nxt: times[i]=max(0,times[nxt[0]]-0.25)
        else: times[i]=0.0
# ensure monotonic
for i in range(1,len(times)):
    if times[i]<times[i-1]: times[i]=times[i-1]+0.05
out=[[round(times[i],3), cwords[i]] for i in range(len(cwords))]
json.dump(out, open(sys.argv[3],'w'))
print(f"aligned {len(out)} words")
for t,w in out[:14]: print(f"  {t:6.2f} {w}")
