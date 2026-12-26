"""Which YCB objects does each ObChange recording contain, and are any repeated? Reads label files only."""
import io,re,sys,urllib.request,zipfile; from collections import Counter,defaultdict
class R(io.RawIOBase):
    def __init__(s,u):
        s.u=u; s.p=0; r=urllib.request.urlopen(urllib.request.Request(u,headers={'Range':'bytes=0-0'}),timeout=40); print(r.status,r.headers.get('Content-Range')); s.n=int(r.headers['Content-Range'].split('/')[1])
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.p
    def seek(s,o,w=0): s.p=o if w==0 else s.p+o if w==1 else s.n+o; return s.p
    def readinto(s,b):
        if s.p>=s.n: return 0
        e=min(s.n,s.p+len(b))-1; d=urllib.request.urlopen(urllib.request.Request(s.u,headers={'Range':f'bytes={s.p}-{e}'}),timeout=60).read(); b[:len(d)]=d; s.p+=len(d); return len(d)

z=zipfile.ZipFile(io.BufferedReader(R('https://researchdata.tuwien.ac.at/api/records/y3ggy-hxp10/files/ObChange.zip/content'),1<<16))
rooms=defaultdict(lambda: defaultdict(list))
for i in z.infolist():
    m=re.match(r'([^/]+)/(scene\d+)/planes/(\d+)/.*_GT\.anno$',i.filename)
    if m and i.file_size:
        for l in z.read(i).decode('utf8','replace').splitlines():
            if l.strip(): rooms[m[1]][m[2]].append(l.split()[0])
tot=rep=0
for r,s in rooms.items():
    print(r,{k:len(v) for k,v in s.items()}); 
    for k,v in s.items():
        c=Counter(v); d={a:b for a,b in c.items() if b>1}; tot+=len(v); 
        if d: rep+=1; print('   repeated names in',k,d)
print('annotated objects',tot,'recordings with a repeated object name',rep)
