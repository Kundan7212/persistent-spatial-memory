import json,sys,re,zipfile
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
R=Path(sys.argv[1]); raw=R/'data/3rscan/raw/dev'
dev=json.loads((R/'splits/3rscan_dev.json').read_text())['rooms']; ids={r['room'] for r in dev}
meta={r['reference']:r for r in json.load(open(R/'data/3rscan/meta/3RScan.json',encoding='utf8')) if r['reference'] in ids}
r0=meta[dev[0]['room']]; print('scan keys',list(r0['scans'][0])); 
ex=next(s['rigid'][0] for m in meta.values() for s in m['scans'] if s['rigid']); print('rigid keys',ex)
T={"float":"<f4","double":"<f8","uchar":"u1","uint8":"u1","ushort":"<u2","uint16":"<u2","short":"<i2","int":"<i4","uint":"<u4"}
def ply(p):
    f=open(p,'rb'); head=[]
    while (l:=f.readline().decode('ascii').strip())!='end_header': head.append(l)
    fmt=[l for l in head if l.startswith('format')][0]; els=[]; 
    for l in head:
        w=l.split()
        if w[0]=='element': els.append([w[1],int(w[2]),[]])
        if w[0]=='property': els[-1][2].append(w[1:])
    v=els[0]; dt=np.dtype([(q[1],T[q[0]]) for q in v[2]])
    if 'ascii' in fmt: a=np.loadtxt(f,max_rows=v[1]); d={q[1]:a[:,i] for i,q in enumerate(v[2])}
    else: d=np.frombuffer(f.read(dt.itemsize*v[1]),dt)
    return fmt,els,d
rig=Counter(); mism=0; miss=Counter(); app=0; frames=[]; lab=defaultdict(Counter); amb=0
for i,room in enumerate(dev):
    m=meta[room['room']]; amb+=len(m['ambiguity']); seen={}
    for vi,vid in enumerate(room['visits']):
        sg=json.load(open(raw/vid/'semseg.v2.json'))['segGroups']; seen[vid]={g['objectId']:g['label'] for g in sg}
        z=zipfile.ZipFile(raw/vid/'sequence.zip'); n=sum(x.endswith('.depth.pgm') for x in z.namelist()); frames.append(n)
        if i==0 and vi==0:
            print(z.read([x for x in z.namelist() if x.endswith('_info.txt')][0]).decode()); print([x for x in z.namelist()][:4]); print('semseg group keys',list(sg[0]), {k:v for k,v in sg[0].items() if k!='segments'})
            fmt,els,d=ply(raw/vid/'labels.instances.annotated.v2.ply'); print(fmt,[(e[0],e[1],e[2]) for e in els])
        if i<6 and vi<2:
            fmt,els,d=ply(raw/vid/'labels.instances.annotated.v2.ply'); o=np.array(d['objectId']).astype(int); fl=[k for k,l in seen[vid].items() if l=='floor']; q=np.isin(o,fl)
            xyz=np.c_[d['x'],d['y'],d['z']][q]; print('floor spread xyz (std)',np.round(xyz.std(0),3))
    ref=seen[room['visits'][0]]
    for s in m['scans']:
        cur=seen[s['reference']]; rm=set(s['removed']); rr={x['instance_reference'] for x in s['rigid']}; nr=set(s['nonrigid'])
        for x in s['rigid']: rig['same id' if x.get('instance_reference')==x.get('instance_rescan') else 'diff id']+=1; rig['present' if x['instance_reference'] in cur else 'not in rescan']+=1; rig['ref has' if x['instance_reference'] in ref else 'ref lacks']+=1
        for o,l in ref.items():
            if o not in cur: miss['removed' if o in rm else 'rigid' if o in rr else 'nonrigid' if o in nr else 'unannotated']+=1
            elif cur[o]!=l: mism+=1
            elif o in rm: miss['removed but present']+=1
        app+=len(set(cur)-set(ref)); miss['nonrigid total']+=len(nr); miss['removed total']+=len(rm)
    for v in seen.values():
        for o,l in v.items(): lab[l][room['room']]+=1
print(rig,dict(miss),'label differs',mism,'appeared',app,'ambiguity groups',amb); print('frames per visit',min(frames),np.median(frames),max(frames),sum(frames))
print({k:sum(v.values()) for k,v in sorted(lab.items())})
