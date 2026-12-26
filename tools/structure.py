"""Checks links, anchors, chapter headings, README rows and leftovers in the Markdown."""
import re,sys,os,glob
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); bad=0
def slug(h): 
    h=re.sub(r'[`*]','',h.strip().lower()); return re.sub(r'[^\w\- ]','',h).replace(' ','-')
files=['README.md','STYLE.md','CHEATSHEET.md']+sorted(glob.glob('docs/*.md'))
heads={f:[slug(l.lstrip('#')) for l in open(f) if l.startswith('#')] for f in files}
rd=open('README.md').read()
for f in files:
    t=open(f).read(); body=re.sub(r'```.*?```','',t,flags=re.S)
    for txt,l in re.findall(r'\[([^\]]*)\]\(([^)]+)\)',body):
        if l.startswith('http'): 
            if 'zcecc22' in l: print('  ext',f,l) if '-v' in sys.argv else None
            continue
        p,_,a=l.partition('#'); q=os.path.normpath(os.path.join(os.path.dirname(f),p)) if p else f
        if not os.path.exists(q) or (a and a not in heads[q]): print('BROKEN',f,l);bad=1
    if t.count('```')%2: bad=1;print('FENCE',f)
    if f.startswith('docs/'):
        n=os.path.basename(f)[:2]; L=t.split('\n')
        title=re.match(r'# (\d\d) — (.+)',L[0])
        if not title or title[1]!=n: bad=1;print('TITLE',f,L[0])
        if not re.match(r'\*After this chapter you .*\*$',L[2]): bad=1;print('OPENING',f)
        if '## Rules of thumb' not in t: bad=1;print('RULES',f)
        if f'| {n} | [{title[2]}]({f})' not in rd: bad=1;print('README ROW',f,title[2])
        w=len(t.split()); 
        if w<700 or w>2700: print('LENGTH',f,w)
    for r in re.findall(r'[Cc]hapters? (\d\d)',body):
        if not glob.glob(f'docs/{r}-*.md'): bad=1;print('CHAPREF',f,r)
    for pat in ['/tmp/claude','\t','TODO: ',r'[=:] \?$',r'\bch\d\d\.b\d']:
        for i,l in enumerate(t.split('\n'),1):
            if re.search(pat,l): bad=1;print('PATTERN',f,i,l[:100])
    if not t.endswith('\n') or t.endswith('\n\n'): bad=1;print('EOF',f)
tot=sum(len(open(f).read().split()) for f in files); print('files',len(files),'words',tot)
sys.exit(bad)
