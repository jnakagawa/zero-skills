import re, sys
# intro/welcome cues an MC or speaker uses
CUES = [
    r'please welcome', r'welcome to the stage', r'give it up for', r'a warm welcome',
    r'our next speaker', r'next up', r'coming to the stage', r"let's welcome",
    r'take it away', r'welcome back', r'please help me welcome', r'round of applause',
    r'stage is yours', r'joining us', r'here to talk', r'gonna talk about', r'going to talk about',
    r"i'm .* from", r'my name is', r'hi everyone', r'hello everyone', r"i'm the", r'i lead', r'i work',
]
CUE_RE = re.compile('|'.join(f'({c})' for c in CUES), re.I)
def scan(path, label):
    hits=[]
    for ln in open(path):
        m=re.match(r'\[(\d+:\d+:\d+)\]\s*(.*)', ln)
        if not m: continue
        ts, txt = m.group(1), m.group(2)
        if CUE_RE.search(txt):
            hits.append((ts, txt))
    print(f"\n===== {label}: {len(hits)} intro-cue hits =====")
    for ts, txt in hits:
        print(f"[{ts}] {txt[:120]}")
scan(sys.argv[1], sys.argv[2])
