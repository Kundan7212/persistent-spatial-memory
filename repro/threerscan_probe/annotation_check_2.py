import json,sys,time; from collections import Counter,defaultdict; from pathlib import Path; from concurrent.futures import ProcessPoolExecutor
import numpy as np; from scipy.spatial import cKDTree
from psm.threerscan import *
raw=Path('data/3rscan/raw/dev'); dev=json.loads(Path('splits/3rscan_dev.json').read_text())['rooms']; meta=load_metadata(Path('data/3rscan/meta/3RScan.json'))
def one(room):
    m=meta[room['room']]; V={}; r=dict(cls=defaultdict(Counter),un=[],rigid=[],miss=Counter(),amb=[],names=[],t=[])
    for vid in room['visits']:
        t0=time.time(); mesh=read_mesh(raw/vid/'labels.instances.annotated.v2.ply'); r['t'].append(time.time()-t0); lab=object_labels(raw/vid)
        s=next((s for s in m['scans'] if s['reference']==vid),None); T=np.eye(4) if s is None else column_major(s['transform'])
        V[vid]=(move(T,mesh.xyz),mesh,lab,s,T)
        for o,g in lab.items():
            q=mesh.owner==o
            if q.sum(): r['cls'][int(np.bincount(mesh.rio27[q]).argmax())][g['label']]+=1
    cl={}
    for v in V.values():
        for o in v[2]:
            q=v[1].owner==o
            if q.sum()>=MIN_VERTICES: cl.setdefault(o,int(np.bincount(v[1].rio27[q]).argmax()))
    ref=V[room['room']]
    for vid,(x,mesh,lab,s,T) in V.items():
        if s is None: continue
        rig={a['instance_reference']:a for a in s['rigid']}; ch=set(s['nonrigid'])
        for o in cl:
            if cl[o] in STRUCTURE or '/other' in (ref[2].get(o) or lab.get(o) or {'label':''})['label']: continue
            a,b=ref[0][ref[1].owner==o],x[mesh.owner==o]; inr,inv=len(a)>=MIN_VERTICES,len(b)>=MIN_VERTICES
            if inr and inv:
                if o in rig:
                    p=move(T@column_major(rig[o]['transform']),a); d0=np.median(cKDTree(p).query(b)[0]); c=np.linalg.norm(p-a,axis=1).mean(); r['rigid'].append((d0,c,np.median(cKDTree(a).query(b)[0])))
                elif o not in ch: r['un'].append((np.median(cKDTree(a).query(b)[0]),ref[2][o]['label'],np.linalg.norm(np.median(a,0)-np.median(b,0))))
            r['miss'][('ref' if inr else 'noref')+('+scan' if inv else '-scan')+(' removed' if o in s['removed'] else '')]+=1
    for grp in m['ambiguity']:
        for p in grp:
            i,j=p['instance_source'],p['instance_target']
            if i<j and i in ref[2] and j in ref[2]: r['amb'].append((ref[2][i]['label'],np.round(sorted(ref[2][i]['obb']['axesLengths']),2).tolist(),np.round(sorted(ref[2][j]['obb']['axesLengths']),2).tolist()))
    r['cls']={k:dict(v) for k,v in r['cls'].items()}; return r
if __name__=='__main__':
    with ProcessPoolExecutor(4) as e: R=list(e.map(one,dev))
    cls=defaultdict(Counter); un=[];rg=[];miss=Counter()
    for r in R:
        for k,v in r['cls'].items(): cls[k].update(v)
        un+=r['un']; rg+=r['rigid']; miss.update(r['miss'])
    for k in sorted(cls): print(k,dict(cls[k].most_common(12)))
    rg=np.array(rg); print('rigid n',len(rg),'after motion median surf dist: med %.3f p90 %.3f max %.3f'%(np.median(rg[:,0]),np.percentile(rg[:,0],90),rg[:,0].max()),'mean displacement <0.05:',(rg[:,1]<.05).sum(),'<0.15',(rg[:,1]<.15).sum())
    u=np.array([x[0] for x in un]); print('unannotated n',len(u),'med %.3f p90 %.3f'%(np.median(u),np.percentile(u,90)),'over .15:',[(x[1],round(x[0],2),round(x[2],2)) for x in sorted(un,reverse=True) if x[0]>.15])
    print(dict(miss)); print('ambiguous pairs'); [print(a) for r in R for a in r['amb']]; print('mesh read s',max(t for r in R for t in r['t']))
