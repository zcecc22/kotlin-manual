#!/usr/bin/env python3
"""Literate checker: compiles and runs the kotlin blocks of a chapter and verifies its claims.
usage: examples.py [--fill] side_dir chapter.md...            compile and run on the JVM
       examples.py --emit out side_dir test_out chapter.md...  write sources for the Android project
       examples.py --check [--fill]                            compare what that run recorded
In a block:  expr // => value     expr // Throws: Type: msg     // prints: x    // Does not compile: msg   // Warning: msg
'?' as the value is filled in with what was observed (--fill)."""
import re,sys,os,subprocess,shutil,json
from concurrent.futures import ThreadPoolExecutor
S=os.environ.get('MANUAL_WORK') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'.work')
KC=f'{S}/kotlinc'; JH=os.environ.get('JAVA_HOME') or f'{S}/jdk'
def jars(): return ':'.join([f'{S}/lib/{j}' for j in sorted(os.listdir(f'{S}/lib')) if j.endswith('.jar')]+[f'{KC}/lib/{j}.jar' for j in ('kotlin-reflect','kotlin-test','kotlin-stdlib','kotlin-test-junit5')])
CP=jars() if os.path.isdir(f'{S}/lib') else ''
ENV=dict(os.environ,JAVA_HOME=JH,JAVA_OPTS='-Xmx2g')
DEF=re.compile(r'^((?:@[\w.:]+(?:\([^)]*\))?\s+)*(?:(?:public|private|internal|protected|open|abstract|sealed|data|value|enum|annotation|inline|infix|operator|tailrec|suspend|final|inner|external)\s+)*)(fun interface|fun|class|interface|object|typealias)\b')
def scan(lines):
    """depth and in-triple state at the start of each line"""
    st=[];d=0;tri=False;blk=False
    for ln in lines:
        st.append((d,tri or blk)); i=0;s=None
        while i<len(ln):
            c=ln[i]
            if blk:
                if ln.startswith('*/',i): blk=False;i+=1
            elif tri:
                if ln.startswith('"""',i): tri=False;i+=2
            elif s:
                if c=='\\': i+=1
                elif c==s: s=None
            elif ln.startswith('"""',i): tri=True;i+=2
            elif c in '"\'': s=c
            elif ln.startswith('//',i): break
            elif ln.startswith('/*',i): blk=True;i+=1
            elif c in '([{': d+=1
            elif c in ')]}': d-=1
            i+=1
    return st
def code_part(ln):
    """split a line into (code, comment)"""
    s=None;i=0
    while i<len(ln):
        c=ln[i]
        if s:
            if c=='\\': i+=1
            elif c==s: s=None
        elif c in '"\'': s=c
        elif ln.startswith('//',i): return ln[:i],ln[i:]
        i+=1
    return ln,''
CONT=re.compile(r'^(\s|\.|\?\.|\}|\)|\]|else\b|catch\b|finally\b|\?:|&&|\|\||field\b|get\(|set\()')
ATT=re.compile(r'^(@[\w.:]+(\(.*\))?\s*$|context\(.*\)\s*$|//|/\*\*|\s\*)')
def chunks(lines):
    out=[];cur=[];st=scan(lines);attach=False
    def endop(l):
        c=code_part(l)[0].rstrip(); return bool(re.search(r'(=|\+|&&|\|\||->|,|\?:|\*)$',c)) and not c.endswith('*/')
    for k,(ln,(d,t)) in enumerate(zip(lines,st)):
        if not ln.strip() and d==0 and not t:
            if cur: out.append(cur);cur=[];attach=False
            continue
        new = d==0 and not t and not CONT.match(ln) and not (cur and endop(cur[-1][1])) and not attach
        if re.match(r'//\s*(=>|Throws)',ln) and cur: new=False
        if new and cur: out.append(cur);cur=[]
        cur.append((k,ln))
        nxt = bool(re.match(r'^((@[\w.:]+(\([^{]*?\))?\s*)+(//.*)?$|context\([^{]*\)\s*$|/\*\*|\s\*)',ln)) and d==0
        attach=nxt
    if cur: out.append(cur)
    res=[]
    for c in out:
        if res and res[-1][0][1].startswith('@') and res[-1][-1][1].startswith(')') and not any(re.match(r'(\w+ )*(class|fun|interface|object|val|var)\b',l) for _,l in res[-1]): res[-1]+=c
        else: res.append(c)
    return res
def parse(path):
    L=open(path).read().split('\n');bl=[];i=0
    while i<len(L):
        m=re.match(r'^((?:> ?)?\s*)```(\w[\w-]*)?\s*$',L[i])
        if m:
            p=m[1];j=i+1
            while not re.match(r'^(?:> ?)?\s*```\s*$',L[j]): j+=1
            body=[]
            for x in L[i+1:j]:
                body.append(x[len(p):] if x.startswith(p) else x.lstrip('>').strip() and x[len(p.rstrip()):].lstrip(' ') if p.strip() else x)
            body=[b if isinstance(b,str) else '' for b in body]
            bl.append(dict(line=i+1,lang=m[2] or '',body=body,prefix=p));i=j
        i+=1
    return L,bl
def names(chunk):
    code=[l for _,l in chunk if not l.lstrip().startswith(('//','*','/*'))]
    t='\n'.join(code); t=re.sub(r'^@\w+\((?:.|\n)*?\n\)\n','',t); t=re.sub(r'^(?:\s*(?:@[\w.:]+(?:\([^\n]*\))?|context\([^\n]*\))\s*(?://[^\n]*)?\n)+','',t)
    t=re.sub(r'^context\([^)]*\)\s*','',t)
    m=DEF.match(t)
    if m:
        r=t[m.end():]
        if m[2]=='fun':
            q=re.match(r'\s*(<.*?>\s+)?(?:[\w<>?,. *()\->]+?\.)?(`[^`]+`|\w+)\s*(<.*?>)?\(',r)
            if not q:
                q=re.search(r'(\w+)\s*\(',r)
                return 'decl',[q[1]] if q else []
            return 'decl',[q[2]]
        q=re.match(r'\s+(`[^`]+`|\w+)',r); return 'decl',[q[1]] if q else []
    m=re.match(r'^((?:public|private|internal|inline)\s+)*const\s+val\s+(\w+)',t)
    if m: return 'decl',[m[2]]
    m=re.match(r'^((?:@\S+|public|private|internal|inline)\s+)*(?:lateinit\s+)?(va[lr])\s+(<.*?>\s+)?([\w<>?, *]+\.)(\w+)',t)
    if m: return 'decl',[m[5]]
    m=re.match(r'^(?:lateinit\s+)?va[lr]\s+(\w+)[^=\n]*(\n\s+(field|get|set)\b)',t)
    if m: return 'decl',[m[1]]
    if re.match(r'^(?:private|internal)\s+(?:lateinit\s+)?va[lr]\s+(\w+)',t): return 'decl',[re.match(r'^(?:private|internal)\s+(?:lateinit\s+)?va[lr]\s+(\w+)',t)[1]]
    m=re.match(r'^(?:lateinit\s+)?va[lr]\s+(\w+)',t)
    if m: return 'val',[m[1]]
    m=re.match(r'^va[lr]\s+[\(\[](.*?)[\)\]]\s*=',t) or re.match(r'^[\(\[](\s*va[lr] .*?)[\)\]]\s*=',t)
    if m: return 'val',[re.sub(r'[:=].*','',re.sub(r'\bva[lr]\s+','',x)).strip() for x in m[1].split(',')]
    if re.match(r'^import\s',t): return 'import',[]
    if re.match(r'^package\s',t): return 'package',[]
    if t.startswith('@file:'): return 'package',[]
    if not t.strip(): return 'comment',[]
    return 'stmt',[]
def side(d,n):
    r=dict(stderr=[],testsrc=[],imports=[],flags=[],skip=[],norun=[],wrap=[],top=[],decl='')
    for f in ('all.kt',f'{n}.kt'):
        p=os.path.join(d,f)
        if not os.path.exists(p): continue
        for ln in open(p).read().split('\n'):
            m=re.match(r'^//!(\w+)\s+(.*)$',ln)
            if m: r[m[1]].extend(m[2].split() if m[1]=='flags' else [m[2]])
            elif ln.startswith('import '): r['imports'].append(ln)
            else: r['decl']+=ln+'\n'
    return r
q=lambda s:json.dumps(s,ensure_ascii=False).replace('$','\\$')
RT='''package mdt
import java.io.*
object T { val res=StringBuilder()
 fun rec(k:String,line:Int,v:String){ res.append(k).append('\\u0001').append(line).append('\\u0001').append(v.replace("\\\\","\\\\\\\\").replace("\\n","\\\\n")).append('\\n') }
 fun show(v:Any?):String=when(v){ is String->"\\""+v.replace("\\\\","\\\\\\\\").replace("\\n","\\\\n").replace("\\t","\\\\t").replace("\\"","\\\\\\"")+"\\""; is Char->"'"+v+"'"; else->v.toString() }
 fun chk(line:Int,v:Any?){ rec("V",line,show(v)) }
 inline fun thr(line:Int,b:()->Any?){ var r="nothing thrown"; try{ val _ = b() }catch(e:Throwable){ r=(e::class.simpleName?:"?")+(e.message?.let{": "+it}?:"") }; rec("T",line,r) }
 fun run(line:Int,b:()->Unit){ val o=System.out; val e=System.err; val buf=ByteArrayOutputStream(); val ps=PrintStream(buf,true,"UTF-8"); cur=buf; System.setOut(ps)
  try{ b() }catch(t:Throwable){ rec("X",line,t.stackTraceToString()) } finally{ System.setOut(o); ps.flush(); rec("O",line,cur.toString("UTF-8")) } }
 var cur=ByteArrayOutputStream()
 fun begin(){ System.out.flush(); cur.reset() } }
'''
def kc(files,out,cp,flags):
    r=subprocess.run([f'{KC}/bin/kotlinc','-no-reflect','-no-stdlib','-jvm-target','25','-jdk-home',JH,'-cp',cp,'-d',out,f'-Xplugin={KC}/lib/kotlinx-serialization-compiler-plugin.jar']+flags+files,capture_output=True,text=True,env=ENV)
    return r.returncode,r.stdout+r.stderr
def build(path,sd):
    """returns generated files + metadata"""
    n=re.match(r'(\d+)',os.path.basename(path))[1]; pk=f'ch{n}'; sc=side(sd,n); L,bl=parse(path)
    seen=[];defs={};vals={};gen=[];meta=dict(neg=[],vals=[],thr=[],prints=[],blocks=[],skipped=[],warn=[],n=n,sc=sc,L=L)
    base='import mdt.T\nimport %s.side.*\n'%pk+'\n'.join(sc['imports'])+'\n'
    gen.append(('Side.kt',f'package {pk}.side\n'+'\n'.join(sc['imports'])+'\n'+sc['decl']))
    for b in bl:
        if b['lang']!='kotlin': continue
        txt='\n'.join(b['body']); ln0=b['line']+1
        strip=re.sub(r'"(\\.|[^"\\])*"','""',re.sub(r'//.*','',txt))
        if '...' in strip or '…' in strip or any(s in txt for s in sc['skip']) or re.match(r'//\s*\S*(\.gradle\.kts|\.java)',txt):
            meta['skipped'].append(ln0);continue
        cks=chunks(b['body']); imp=list(seen);top=[];body=[];mydef=set();myval={};neg=[]
        whole=re.match(r'\s*// Does not compile(?::\s*(.*))?$',b['body'][0]) if b['body'] else None
        exp=[]
        for ck in cks:
            kind,nm=names(ck); text='\n'.join(l for _,l in ck)
            m=None
            if not whole:
                for k,l in ck:
                    m=re.search(r'// Does not compile(?::\s*(.*))?$',l)
                    if m: neg.append((ln0+k,kind,text,m[1]));break
                if m: continue
            for k,l in ck:
                m=re.search(r'// Warning: (.*)$',l)
                if m: meta['warn'].append((ln0+k,m[1]))
            if kind=='val' and nm and nm[0] in sc['top']: kind='decl'
            if kind=='import': new=[x for x in text.split('\n') if x.split('//')[0].strip() not in sc['imports'] and x not in imp];imp+=new;seen+=new;continue
            if kind in('package',): continue
            if kind=='decl':
                t=re.sub(r'(?m)^private (?=(\w+ )*(fun|class|interface|object|val|var|const|data|sealed|suspend))','internal ' if False else '',text)
                top.append(t); mydef|=set(nm)
                continue
            if kind=='comment': continue
            # claims
            last=ck[-1]; claim=None
            for k,l in reversed(ck):
                cm=l if l.lstrip().startswith('//') else code_part(l)[1]
                m=re.match(r'\s*//\s*=>\s?(.*)$',cm)
                if m: claim=('V',ln0+k,m[1]);break
                m=re.match(r'\s*// Throws(?::\s*(.*))?$',cm)
                if m: claim=('T',ln0+k,m[1] or '');break
            if kind=='val':
                for x in nm: myval[x]=(text,ln0+ck[0][0])
            if claim and claim[0]=='V':
                meta['vals'].append(claim)
                if kind=='val': body.append(text+f'\nT.chk({claim[1]},{nm[0]})')
                else: body.append(f'val __r{claim[1]} = {text}\nT.chk({claim[1]},__r{claim[1]})')
            elif claim:
                meta['thr'].append(claim); body.append(f'T.thr({claim[1]}) {{\n{text}\n}}')
            else: body.append(text)
        # expected prints
        k=0;B=b['body']
        while k<len(B):
            m=re.match(r'^(.*?)// prints:\s?(.*)$',B[k])
            if m:
                if m[2].strip(): exp.append((ln0+k,m[2],'i'))
                else:
                    j=k+1;ls=[]
                    ind=m[1]
                    while j<len(B) and re.match(r'^\s*//( |$)',B[j]) and B[j].startswith(ind): ls.append((ln0+j,B[j][len(ind):][3:]));j+=1
                    exp.append((ln0+k,ls,'b'));k=j-1
            k+=1
        ids=set(re.findall(r'(?<![.\w])[A-Za-z_]\w*',txt))|set(re.findall(r'\.(\w+)',txt))|set(re.findall(r'`[^`]+`',txt))
        def need(i,seen):
            o=[]
            for x in sorted(i):
                if x in vals and x not in myval and x not in mydef and x not in seen:
                    seen.add(x); t=vals[x][0]
                    o+=need(set(re.findall(r'(?<![.\w])[A-Za-z_]\w*',t))-{x},seen)
                    if t not in o:o.append(t)
            return o
        pre=need(set(re.findall(r'(?<![.\w])[A-Za-z_]\w*',re.sub(r'//.*','',txt))),set())
        order={v[0]:v[1] for v in vals.values()}; pre.sort(key=lambda t:order.get(t,0))
        allids=ids|set(re.findall(r'\w+','\n'.join(pre)))
        ximp=[f'import {defs[x]}.{x}' for x in sorted(allids) if x in defs and x not in mydef]
        P=f'{pk}.b{ln0}'
        head=f'package {P}\n{base}'+'\n'.join(ximp+imp)+'\n'
        opt='@file:Suppress("UNUSED_VARIABLE","UNUSED_EXPRESSION","UNUSED_PARAMETER","UNUSED_ANONYMOUS_PARAMETER","ASSIGNED_BUT_NEVER_ACCESSED_VARIABLE","VARIABLE_WITH_REDUNDANT_INITIALIZER")\n'
        wrap=next((w.split(' ',1)[0] for w in sc['wrap'] if w.split(' ',1)[1] in txt),None)
        W=(lambda c:f'fun __run() = kotlinx.coroutines.runBlocking<Unit> {{\n{c}\n}}\n') if wrap is None else (lambda c:f'@androidx.compose.runtime.Composable fun __run() {{\n{c}\n}}\n') if wrap=='composable' else (lambda c:f'fun __run() {{\n{c}\n}}\n')
        if whole:
            c='\n'.join(top)+'\n'+W('\n'.join(pre+body)); meta['neg'].append((ln0,whole[1],opt+head.replace(P,P+'n',1)+c));continue
        for (l,kind,t,msg) in neg:
            c='\n'.join(top)
            if kind=='decl': c+='\n'+t+'\n'+W('\n'.join(pre+body))
            else: c+='\n'+W('\n'.join(pre+body+[t]))
            meta['neg'].append((l,msg,opt+head.replace(P,f'{P}n{l}',1)+c))
        hasmain=any(re.search(r'^(suspend )?fun main\((.*?)\)',t,re.M) for t in top)
        src=opt+head+'\n'.join(top)+'\n'
        if body: src+=W('\n'.join(pre+(['T.begin()'] if pre else [])+body))
        gen.append((f'b{ln0}.kt',src))
        run=not any(s in txt for s in sc['norun'])
        if body and run and wrap!='composable': meta['blocks'].append((ln0,f'{P}.__run()'))
        elif hasmain and run:
            mm=re.search(r'^(suspend )?fun main\((.*?)\)',''.join(t+'\n' for t in top),re.M)
            call=f'{P}.main({"emptyArray()" if mm[2].strip() else ""})'
            meta['blocks'].append((ln0,f'kotlinx.coroutines.runBlocking{{ {call} }}' if mm[1] else call))
        if exp: meta['prints'].append((ln0,exp))
        for x in mydef-{'main'}: defs[x]=P
        for x in mydef: vals.pop(x,None)
        vals.update(myval)
        for x in myval: defs.pop(x,None)
    return pk,gen,meta
def go(path,sd,fill):
    pk,gen,m=build(path,sd); name=os.path.basename(path); d=f'{S}/out/{os.path.basename(sd)}/{m["n"]}'
    shutil.rmtree(d,ignore_errors=True);os.makedirs(d+'/src');os.makedirs(d+'/neg')
    main='package %s\nfun main(){\n%s\njava.io.File(%s).writeText(mdt.T.res.toString()); System.exit(0) }\n'%(pk,'\n'.join(f'mdt.T.run({l}) {{ {c} }}' for l,c in m['blocks']),q(d+'/res'))
    gen+= [('Main.kt',main),('Rt.kt',RT)]
    for f,s in gen: open(f'{d}/src/{f}','w').write(s)
    msgs=[]
    rc,o=kc([f'{d}/src/{f}' for f,_ in gen],d+'/cls',CP,m['sc']['flags'])
    for x in re.split(r'\n(?=\S*/src/|warning:|error:|exception:)',o):
        w=re.match(r'.*?/src/(\w+)\.kt:(\d+):\d+: (warning|error): (.*)',x)
        if w:
            if w[3]=='warning' and any(w[1]==f'b{0}' for _ in ()): continue
            if w[3]=='warning' and any(e[1].strip() in x for e in m['warn'] if e[1]!='?'): continue
            if 'on arrays compares only references' in x: continue
            msgs.append(f'  {w[3]} block@{w[1][1:]}: {x.split(": ",1)[1] if ": " in x else x}')
        elif x.strip() and rc and not x.startswith('warning: language'): msgs.append('  '+x[:600])
    edits={}
    if rc==0:
        try: r=subprocess.run([f'{JH}/bin/java','--enable-native-access=ALL-UNNAMED','-cp',f'{d}/cls:{CP}',f'{pk}.MainKt'],capture_output=True,text=True,timeout=120,cwd=d); 
        except subprocess.TimeoutExpired: msgs.append('  RUN TIMEOUT'); r=None
        if r and r.stderr.strip() and not any(x in r.stderr for x in m['sc']['stderr']): msgs.append('  stderr: '+r.stderr[:1500])
        res={}
        if os.path.exists(d+'/res'):
            for ln in open(d+'/res').read().split('\n'):
                if ln:
                    k,l,v=ln.split('\x01'); res[(k,int(l))]=re.sub(r'\\(.)',lambda z:{'n':'\n'}.get(z[1],z[1]),v)
        for (k,l),v in res.items():
            if k=='X': msgs.append(f'  EXCEPTION block@{l}: '+v[:900])
        for t,l,e in m['vals']+m['thr']:
            v=res.get((t,l)); 
            if v is None: 
                if any(True for b in m['blocks']): msgs.append(f'  line {l}: no value recorded'); 
                continue
            ex=re.split(r'\s{3,}',e.strip())[0].strip()
            if ex=='?': edits[l]=lambda s,v=v:re.sub(r'(=> |Throws: )\?',lambda z:z[1]+v,s,count=1)
            elif t=='V' and ex!=v.replace('\n',' '): msgs.append(f'  line {l}: claims {ex} got {v}')
            elif t=='T' and (not v.startswith(ex) or v=='nothing thrown'): msgs.append(f'  line {l}: claims throws {ex!r} got {v}')
        withexp=set()
        for l0,exp in m['prints']:
            withexp.add(l0); out=res.get(('O',l0))
            if out is None: msgs.append(f'  block@{l0}: prints not checked (not run)');continue
            got=[x.rstrip() for x in out.rstrip('\n').split('\n')]; want=[]
            if len(exp)==1 and exp[0][1]=='?': 
                l=exp[0][0]; edits[l]=lambda s,got=got:s.replace('// prints: ?','// prints:' + ''.join('\n'+s[:s.index('// prints')]+('// '+g).rstrip() for g in got) if (len(got)>1 or s.lstrip().startswith('//')) else '// prints: '+got[0]); continue
            for l,e,k in exp:
                if k=='i': want.append(e.rstrip())
                else: want+=[x[1].rstrip() for x in e]
            if '?' in want and len(want)==len(got):
                for (l,e,k),g in zip([x for x in exp],got):
                    if e=='?': edits[l]=lambda s,g=g:s.replace('// prints: ?','// prints: '+g)
                want=[g if w=='?' else w for w,g in zip(want,got)]
            if want!=got: msgs.append(f'  block@{l0}: prints mismatch\n    want: {want}\n    got:  {got}')
        for (k,l),v in res.items():
            if k=='O' and v.strip() and l not in withexp: msgs.append(f'  note block@{l}: unlabelled output {v[:300]!r}')
        def neg(x):
            l,msg,src=x; f=f'{d}/neg/n{l}.kt'; open(f,'w').write(src)
            rc,o=kc([f],f'{d}/neg/o{l}',f'{d}/cls:{CP}',m['sc']['flags']); er=re.findall(r'error: (.*)',o); return l,msg,rc,er
        with ThreadPoolExecutor(8) as ex:
            for l,msg,nrc,er in ex.map(neg,m['neg']):
                nz=lambda s:re.sub(r"[`'’\"]",'',s).rstrip('.')
                if nrc==0: msgs.append(f"  line {l}: DOES compile")
                elif msg=='?': edits[l]=lambda s,er=er:s.replace('compile: ?','compile: '+er[0].rstrip('.'))
                elif msg and not any(nz(msg) in nz(e) for e in er): msgs.append(f'  line {l}: claims {msg!r}; errors {er[:4]}')
                elif not msg: msgs.append(f'  note line {l}: error is {er[:2]}')
        for l,w in m['warn']:
            if w=='?' : msgs.append(f'  line {l}: fill warning by hand')
            elif w.strip() not in o: msgs.append(f'  line {l}: warning {w!r} not reported')
    if fill and edits:
        L=m['L']
        for l,f in edits.items(): L[l-1]=f(L[l-1])
        open(path,'w').write('\n'.join(L))
        msgs.append(f'  filled {len(edits)}: '+'; '.join(L[l-1].strip()[:150] for l in sorted(edits)))
    tot=len(gen)-3; msgs=[x for x in msgs if x.strip()]
    return f'{name}: {"OK" if rc==0 and not [x for x in msgs if not x.startswith(("  note","  filled"))] else "PROBLEMS"} compiled={tot} run={len(m["blocks"])} values={len(m["vals"])+len(m["thr"])} prints={len(m["prints"])} neg={len(m["neg"])} skipped={m["skipped"]}\n'+'\n'.join(msgs[:14])
if __name__=='__main__':
    a=sys.argv[1:]; fill='--fill' in a; a=[x for x in a if x!='--fill']
    if a[0]=='--check':
        wrong=0
        for n,c in json.load(open(f'{S}/out/a-claims.json')).items():
            f=f'{S}/out/a-{n}.res'; res={}
            if not c['run']: continue
            if not os.path.exists(f): print(n,'NO RESULT');wrong+=1;continue
            for ln in open(f).read().split('\n'):
                if ln: k,l,v=ln.split('\x01'); res[(k,int(l))]=re.sub(r'\\(.)',lambda z:{'n':'\n'}.get(z[1],z[1]),v)
            L=open(c['path']).read().split('\n'); ch=False; bad=0
            for (k,l),v in res.items():
                if k=='X': print(n,l,'EXC',v[:700]);bad+=1
            for t,l,e in c['vals']+c['thr']:
                v=res.get((t,l)); ex=re.split(r'\s{3,}',e.strip())[0].strip()
                if v is None: print(n,l,'not recorded',e);bad+=1
                elif ex=='?' and fill: L[l-1]=re.sub(r'(=> |Throws: )\?',lambda z:z[1]+v,L[l-1],count=1);ch=True;print(n,l,'filled',v[:200])
                elif (t=='V' and ex!=v.replace('\n',' ')) or (t=='T' and not v.startswith(ex)): print(n,l,'claims',ex,'got',v[:300]);bad+=1
            for l0,exp in c['prints']:
                out=res.get(('O',l0))
                if out is None: print(n,l0,'prints not run');bad+=1;continue
                got=[x.rstrip() for x in out.rstrip('\n').split('\n')];want=[]
                for l,e,k in exp: want+= [e.rstrip()] if k=='i' else [x[1].rstrip() for x in e]
                if want!=got: print(n,l0,'prints want',want,'got',got);bad+=1
            if ch: open(c['path'],'w').write('\n'.join(L))
            print(n,'claims',len(c['vals'])+len(c['thr']),'prints',len(c['prints']),'bad',bad); wrong+=bad
        sys.exit(1 if wrong else 0)
    if a[0]=='--emit':
        out,sd,tdir=a[1],a[2],a[3]; shutil.rmtree(out,ignore_errors=True);os.makedirs(out); shutil.rmtree(out+'-neg',ignore_errors=True);os.makedirs(out+'-neg')
        shutil.rmtree(tdir,ignore_errors=True);os.makedirs(tdir)
        open(out+'/Rt.kt','w').write(RT); claims={}; T='package mdtest\nimport org.junit.*\nimport org.junit.runner.RunWith\n@RunWith(androidx.test.ext.junit.runners.AndroidJUnit4::class)\nclass GenTest {\n'
        for p in a[4:]:
            pk,gen,m=build(p,sd); O=tdir if m['sc']['testsrc'] else out; os.makedirs(f'{O}/{pk}',exist_ok=True)
            for f,s_ in gen: open(f'{O}/{pk}/{f}','w').write(s_)
            for l,msg,src in m['neg']: open(f'{out}-neg/{pk}_{l}.kt','w').write(src)
            rel={x[0] for x in m['prints']}|{b for b,_ in m['blocks'] for t_,l,e in m['vals']+m['thr'] if any(f==f'b{b}.kt' and f'({l},' in s_ or f==f'b{b}.kt' and f'({l})' in s_ for f,s_ in gen)}
            calls='\n'.join(f'mdt.T.run({l}) {{ {c} }}' for l,c in m['blocks'] if l in rel)
            if calls: T+=f'@Test fun {pk}() {{ mdt.T.res.clear(); {pk}.side.setup(androidx.test.core.app.ApplicationProvider.getApplicationContext()); {calls}\n java.io.File("{S}/out/a-{m["n"]}.res").writeText(mdt.T.res.toString()) }}\n'
            claims[m['n']]=dict(path=os.path.abspath(p),vals=m['vals'],thr=m['thr'],prints=m['prints'],neg=[x[:2] for x in m['neg']],warn=m['warn'],run=[l for l,_ in m['blocks'] if l in rel])
            print(os.path.basename(p),'compiled',len(gen)-1,'skipped',m['skipped'],'neg',[x[0] for x in m['neg']],'run',claims[m['n']]['run'])
        open(tdir+'/GenTest.kt','w').write(T+'}\n'); json.dump(claims,open(f'{S}/out/a-claims.json','w'))
        sys.exit()
    sd=a[0]
    with ThreadPoolExecutor(6) as ex:
        rs=list(ex.map(lambda p:go(p,sd,fill),a[1:]))
    for r in rs: print(r.strip())
    sys.exit(1 if any(': PROBLEMS' in r for r in rs) else 0)
