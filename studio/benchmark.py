"""Compare decoded edits, not player thumbnails. Python 3.12; seconds relative to first frame."""
import argparse, av, cv2, numpy as np, json, pathlib, subprocess, csv, hashlib
from statistics import median
P=argparse.ArgumentParser()
P.add_argument('file',type=pathlib.Path)
P.add_argument('out',type=pathlib.Path)
P.add_argument('--reference',type=pathlib.Path)
P.add_argument('--beats',type=pathlib.Path,help='verified board CSV: start,end,role,source')
P.add_argument('--retention',type=pathlib.Path,help='observed series CSV: second,percent')
P.add_argument('--threshold',type=float,default=23)
a=P.parse_args()
cv2.setNumThreads(1)
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(name,data):
    (a.out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False))
def sec(x):return round(float(x),4)
def intervals(x):
    return [sec(y-z) for z,y in zip(x,x[1:])]
a.out.mkdir(parents=True,exist_ok=False)
container=av.open(str(a.file))
video=container.streams.video[0]
fps=float(video.average_rate or 30)
prior=anchor=None
times=[]; cuts=[]; movement=[]; lights=[]; contact=[]
audio=bool(container.streams.audio)
for f in container.decode(video):
    if f.time is None:raise ValueError('Missing frame timestamp. Normalize a proxy before comparison.')
    if not times:origin=f.time
    t=sec(f.time-origin)
    if times and t<=times[-1]:raise ValueError('Nonmonotonic display timestamps')
    times.append(t)
    w=160; h=max(32,round(w*f.height/f.width))
    bgr=f.reformat(width=w,height=h,format='bgr24').to_ndarray()
    g=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
    lights.append(float(g.mean()))
    if prior is not None:
        change=float(cv2.absdiff(bgr,prior).mean())
        if change>=a.threshold:
            cuts.append(dict(s=t,frame=len(times)-1,change=sec(change)))
            anchor=None
    prior=bgr
    if anchor is None:anchor=(g,t)
    elif t-anchor[1]>=.095:
        flow=cv2.calcOpticalFlowFarneback(anchor[0],g,None,.5,2,13,2,5,1.1,0)
        speed=np.linalg.norm(flow,axis=2)
        active=speed>max(.4,float(np.percentile(speed,80)))
        vec=np.median(flow[active],axis=0) if active.any() else [0,0]
        movement.append([t,sec(np.mean(speed)/w/(t-anchor[1])),sec(vec[0]),sec(vec[1])])
        anchor=g,t
    if t<3 and len(contact)<=int(t*4):
        tile=bgr.copy()
        cv2.putText(tile,f'{t:.2f}s',(3,h-7),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,0,0),3)
        cv2.putText(tile,f'{t:.2f}s',(3,h-7),cv2.FONT_HERSHEY_SIMPLEX,.4,(255,255,255),1)
        contact.append(tile)
container.close()
if not times:raise ValueError('No frames')
end=sec(times[-1]+(median(intervals(times)) if len(times)>1 else 1/fps))
while len(contact)%4:contact.append(np.zeros_like(contact[0]))
assert cv2.imwrite(str(a.out/'opening.jpg'),np.vstack([np.hstack(contact[i:i+4]) for i in range(0,len(contact),4)]))
events=[]
if audio:
    # 10 ms broadband attack candidates. Not musical beat locations.
    buf=subprocess.check_output(['ffmpeg','-v','error','-i',str(a.file.resolve()),'-map','0:a:0','-ar','16000','-ac','1','-f','f32le','-'])
    samples=np.frombuffer(buf,dtype='<f4')
    if len(samples)>=480:
        db=10*np.log10(1e-12+np.mean(samples[:len(samples)//160*160].reshape(-1,160)**2,axis=1))
        for i in range(2,len(db)-1):
            if db[i]>-42 and db[i]-db[i-2]>7 and (not events or i/100-events[-1]>=.1):events.append(i/100)
for c in cuts:
    s=c['s']
    c['attack_delta_ms']=round(1000*(min(events,key=lambda x:abs(x-s))-s)) if events else None
    left=[v for t,m,v,y in movement if s-.35<t<s and abs(v)>.5]
    right=[v for t,m,v,y in movement if s<t<s+.35 and abs(v)>.5]
    c['check_horizontal_reversal']=bool(left and right and median(left)*median(right)<0)
edges=[0]+[x['s'] for x in cuts]+[end]
shots=intervals(edges)
metrics=dict(seconds=end,frames=len(times),cut_candidates=len(cuts),median_shot_s=sec(median(shots)),cuts_per_min=sec(60*len(cuts)/end),opening_cuts=sum(x['s']<3 for x in cuts),mean_luma=sec(np.mean(lights)),median_flow_widths_s=sec(median([x[1] for x in movement])) if movement else None)
with a.file.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
r=dict(media_sha256=sha,threshold=a.threshold,metrics=metrics,cuts=cuts,flash_review_s=[edges[i] for i,v in enumerate(shots) if v<=3.1/fps],audio_attack_candidates=events,warning='Candidates only. Check cuts, masked transitions, subject direction and music against the timeline. No inferred audience data.')
if a.reference:
    ref=json.loads(a.reference.read_text())
    if ref['threshold']!=a.threshold:raise ValueError('Threshold mismatch')
    r['reference_sha256']=ref['media_sha256']
    r['delta_vs_reference']={k:sec(v-ref['metrics'][k]) for k,v in metrics.items() if v is not None and ref['metrics'].get(k) is not None}
board=[]
if a.beats:
    for b in rows(a.beats):
        x,y=float(b['start']),float(b['end'])
        if not (0<=x<y<=end+1/fps and b['source'].strip()):raise ValueError(b)
        board.append(dict(start=x,end=y,role=b['role'],source=b['source']))
    r['board_first_s']={role:min((b['start'] for b in board if b['role']==role),default=None) for role in ['promise','proof','brand','payoff','cta']}
    p=r['board_first_s']
    r['promise_to_proof_s']=sec(p['proof']-p['promise']) if None not in (p['proof'],p['promise']) else None
if a.retention:
    data=[(float(q['second']),float(q['percent'])) for q in rows(a.retention)]
    if len(data)<2 or any(not(0<=t<=end and 0<=v and np.isfinite(v)) for t,v in data) or any(t<=0 for t in intervals([t for t,v in data])):raise ValueError('Invalid retention series')
    changes=[]
    for (u,w),(t,v) in zip(data,data[1:]):
        changes.append(dict(window=[u,t],delta_pp=sec(v-w),pp_per_second=sec((v-w)/(t-u)),beats=[b for b in board if b['start']<t and b['end']>u],cuts=[x['s'] for x in cuts if u<x['s']<=t]))
    r['observed_declines']=sorted([x for x in changes if x['delta_pp']<0],key=lambda x:x['pp_per_second'])[:5]
    r['observed_rises']=sorted([x for x in changes if x['delta_pp']>0],key=lambda x:-x['pp_per_second'])[:5]
save('motion.json',movement)
save('benchmark.json',r)
print(metrics)
