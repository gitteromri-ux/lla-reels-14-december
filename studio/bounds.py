"""Frame-indexed layout lint for measured rectangles. Inputs must match actual export pixels."""
import argparse,pathlib,json,math,itertools
p=argparse.ArgumentParser()
p.add_argument('layout',type=pathlib.Path)
p.add_argument('report',type=pathlib.Path)
a=p.parse_args()
data=json.loads(a.layout.read_text())
w,h=data['size']
if min(w,h)<=0 or not data['placement'].strip() or data['frames']<1:raise ValueError('Specification missing')
def box(b):
    l,t,r,d=b
    if not (all(math.isfinite(i) for i in b) and l<r and t<d):raise ValueError(b)
    return b
def intersects(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
def contains(a,b):return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]
safe=box(data['safe'])
if not contains([0,0,w,h],safe):raise ValueError('Safe box outside frame')
masks=[box(b) for b in data['ui']]
if len(data['samples'])!=data['frames']:raise ValueError('Incomplete frame coverage')
issues={}
def warn(tag,i):
    runs=issues.setdefault(tag,[])
    if runs and runs[-1][1]==i-1:runs[-1][1]=i
    else:runs.append([i,i])
seen=set()
for i,items in enumerate(data['samples']):
    for k,b in items.items():
        box(b)
        seen.add(k)
        if k.startswith('protect:'):continue
        if not contains(safe,b):warn('safe:'+k,i)
        if any(intersects(b,m) for m in masks):warn('ui:'+k,i)
    for x,y in itertools.combinations(sorted(items),2):
        if x.startswith('protect:') and y.startswith('protect:'):continue
        if intersects(items[x],items[y]):warn('collision:'+x+'|'+y,i)
missing=sorted(set(data['required'])-seen)
if not data['required']:raise ValueError('Declare expected overlays')
result=dict(placement=data['placement'],size=[w,h],frames=data['frames'],inclusive_ranges=issues,missing=missing)
with a.report.open('x') as f:json.dump(result,f,indent=2)
print(result)
if issues or missing:raise SystemExit(2)
