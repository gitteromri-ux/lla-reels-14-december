"""Find collateral picture changes in an edit with locked timing. Compare full raster."""
import argparse,av,cv2,numpy as np,itertools,json,pathlib,hashlib
p=argparse.ArgumentParser()
p.add_argument('baseline',type=pathlib.Path)
p.add_argument('revision',type=pathlib.Path)
p.add_argument('out',type=pathlib.Path)
p.add_argument('--allow',action='append',default=[],help='inclusive first:last:x:y:width:height in output pixels')
p.add_argument('--threshold',type=int,default=16)
p.add_argument('--pixels',type=int,default=64)
a=p.parse_args()
if not 0<=a.threshold<255 or a.pixels<1:raise ValueError('Invalid tolerance')
boxes=[list(map(int,b.split(':'))) for b in a.allow]
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
a.out.mkdir(exist_ok=False,parents=True)
changed=[];allowed=[];maxpix=0;count=0
def mark(out,i):
    if out and out[-1][1]==i-1:out[-1][1]=i
    else:out.append([i,i])
with av.open(str(a.baseline)) as l,av.open(str(a.revision)) as r:
    for i,(x,y) in enumerate(itertools.zip_longest(l.decode(video=0),r.decode(video=0))):
        if x is None or y is None or x.time is None or y.time is None or abs(x.time-y.time)>.001 or (x.width,x.height)!=(y.width,y.height):raise ValueError(f'Frame count, timing or geometry diverges at {i}; reconcile first')
        count+=1
        u,v=x.to_ndarray(format='bgr24'),y.to_ndarray(format='bgr24')
        diff=np.max(cv2.absdiff(u,v),axis=2)
        mask=np.zeros_like(diff)
        for first,last,b,c,w,h in boxes:
            if not (0<=first<=last and 0<=b<b+w<=x.width and 0<=c<c+h<=x.height):raise ValueError('Invalid exception')
            if first<=i<=last:mask[c:c+h,b:b+w]=1
        if np.count_nonzero((diff>a.threshold)&(mask==1))>=a.pixels:mark(allowed,i)
        diff[mask==1]=0
        n=int(np.count_nonzero(diff>a.threshold))
        if n>=a.pixels:
            mark(changed,i)
            if n>maxpix:
                maxpix=n
                panel=np.hstack([u,v,cv2.applyColorMap(diff,cv2.COLORMAP_INFERNO)])
                assert cv2.imwrite(str(a.out/'worst.png'),panel)
                worst=i
if count==0 or any(b[1]>=count for b in boxes):raise ValueError('Missing frames or invalid exception end')
report=dict(baseline=digest(a.baseline),revision=digest(a.revision),frames=count,exceptions=boxes,threshold=a.threshold,pixels=a.pixels,inside_ranges=allowed,unexpected_ranges=changed,worst_frame=worst if maxpix else None,max_unexpected_pixels=maxpix,scope='Picture only. Not audio or editorial clearance.')
(a.out/'changes.json').write_text(json.dumps(report,indent=2))
print(report)
if changed:raise SystemExit(2)
