"""Rank the start of a cleared insert against a specific outgoing frame."""
import argparse,cv2,numpy as np,json,pathlib
p=argparse.ArgumentParser()
p.add_argument('outgoing')
p.add_argument('last',type=int)
p.add_argument('output',type=pathlib.Path)
p.add_argument('clips',nargs='+')
p.add_argument('--stride',type=int,default=2)
p.add_argument('--hold',type=int,default=8)
a=p.parse_args()
if a.last<1 or min(a.stride,a.hold)<1:raise ValueError('Need preceding frame, positive stride and hold')
cv2.setNumThreads(1)
def frames(path):
    cap=cv2.VideoCapture(path)
    if not cap.isOpened():raise ValueError(path)
    try:
        while True:
            ok,b=cap.read()
            if not ok:return
            yield cv2.resize(b,(192,round(192*b.shape[0]/b.shape[1])),interpolation=cv2.INTER_AREA)
    finally:cap.release()
def features(x,y,first):
    g,h=[cv2.cvtColor(k,cv2.COLOR_BGR2GRAY) for k in (x,y)]
    f=x if first else y
    if np.mean(cv2.absdiff(x,y))>45:return None
    gray=g if first else h
    edge=cv2.GaussianBlur(cv2.Canny(gray,45,105).astype('float32'),(9,9),2)
    flow=cv2.calcOpticalFlowFarneback(g,h,None,.5,3,17,3,5,1.1,0)
    moving=np.linalg.norm(flow,axis=2)>.35
    vec=np.median(flow[moving],axis=0) if moving.any() else np.zeros(2)
    return cv2.cvtColor(f,cv2.COLOR_BGR2LAB).mean(axis=(0,1)),edge,vec,gray.mean()
prior=None
for i,b in enumerate(frames(a.outgoing)):
    if i==a.last:break
    prior=b
else:raise ValueError('Outgoing frame not found')
base=features(prior,b,False)
if base is None:raise ValueError('Outgoing pair crosses a discontinuity; choose another endpoint')
def center(e):
    z=cv2.moments(e)
    return np.array([z['m10'],z['m01']])/max(1,z['m00'])
prev_edge=features(prior,b,True)[1]
delta=center(base[1])-center(prev_edge)
if np.linalg.norm(delta)<18 and prev_edge.any() and base[1].any():
    predicted=cv2.warpAffine(base[1],np.float32([[1,0,delta[0]],[0,1,delta[1]]]),(b.shape[1],b.shape[0]))
    base=base[0],predicted,base[2],base[3]
def distance(q):
    c,e,v,l=base; d,z,w,m=q
    shape=1-float((e*z).sum()/max(1,np.linalg.norm(e)*np.linalg.norm(z)))
    motion=float(np.linalg.norm(v-w)/(1+np.linalg.norm(v)+np.linalg.norm(w)))
    color=float(np.linalg.norm(c-d)/255)
    return dict(cost=round(.4*shape+.35*motion+.25*color,6),edge_gap=round(shape,5),motion_gap=round(motion,5),lab_gap=round(color,5),luma_delta=round(float(m-l),3))
pool=[]
for path in a.clips:
    if pathlib.Path(path).samefile(a.outgoing):raise ValueError('Use distinct approved source files, not a replay of the outgoing shot')
    prev=None;local=[];n=0
    for j,f in enumerate(frames(path)):
        n=j+1
        if f.shape!=b.shape:raise ValueError('Use matching display-aspect proxies')
        if prev is not None and (j-1)%a.stride==0:
            parts=features(prev,f,True)
            if parts is not None:local.append(dict(path=path,start=j-1,**distance(parts)))
        prev=f
    pool.extend(q for q in local if q['start']+a.hold<=n)
best=[]
for q in sorted(pool,key=lambda x:x['cost']):
    if any(v['path']==q['path'] and abs(v['start']-q['start'])<a.hold for v in best):continue
    best.append(q)
    if len(best)==5:break
if not best:raise ValueError('No eligible candidates')
a.output.mkdir(exist_ok=False,parents=True)
rows=[]
for q in best:
    it=frames(q['path'])
    for j,f in enumerate(it):
        if j==q['start']:break
    rows.append(np.hstack([prior,b,f,next(it)]))
    it.close()
assert cv2.imwrite(str(a.output/'joins.png'),np.vstack(rows))
(a.output/'rank.json').write_text(json.dumps(best,indent=2))
print(best[0])
