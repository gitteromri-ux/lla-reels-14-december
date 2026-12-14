"""Compare source locks and create a visual proof sheet. Never grants creative approval."""
import argparse,hashlib,json,pathlib
from PIL import Image,ImageOps,ImageColor,ImageDraw
p=argparse.ArgumentParser()
p.add_argument('manifest',type=pathlib.Path)
p.add_argument('out',type=pathlib.Path)
a=p.parse_args()
m=json.loads(a.manifest.read_text(encoding='utf-8'))
def path(s):return a.manifest.parent/s
def sha(s):
    with path(s).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(s):
    with Image.open(path(s)) as im:
        im=ImageOps.exif_transpose(im).convert('RGBA')
        return Image.alpha_composite(Image.new('RGBA',im.size,'white'),im).convert('RGB')
ref,art=map(load,[m['reference'],m['export']])
issues=[]
if list(art.size)!=m['size']:issues.append('dimensions')
if m['approved_copy']!=m['used_copy']:issues.append('copy')
locks=[]
if not m['locks']:issues.append('missing source locks')
for x in m['locks']:
    a1,a2=sha(x['approved']),sha(x['used'])
    locks.append(dict(role=x['role'],approved=a1,used=a2))
    if a1!=a2:issues.append('source:'+x['role'])
samples=[]
for c in m.get('colors',[]):
    x,y=c['x'],c['y']
    if not 0<=x<art.width or not 0<=y<art.height:raise ValueError('Color coordinate outside artwork')
    rgb=art.getpixel((x,y)); goal=ImageColor.getrgb(c['hex'])
    if len(goal)!=3:raise ValueError('Use RGB without alpha')
    delta=max(abs(i-j) for i,j in zip(rgb,goal))
    samples.append(dict(x=x,y=y,rgb=rgb,target=goal,max_channel_delta=delta))
    if delta>c.get('tolerance',12):issues.append(f'color:{x},{y}')
sheet=Image.new('RGB',(776,1096),'#17191c')
draw=ImageDraw.Draw(sheet)
for k,img in enumerate([ref,art]):
    cx=196+384*k
    draw.text((cx-180,12),['Approved reference','Candidate export'][k],fill='white',font_size=17)
    for y,w,h,gray in [(44,360,640,False),(708,160,284,False),(708,160,284,True)]:
        thumb=ImageOps.contain(img,(w,h),Image.Resampling.LANCZOS)
        if gray:thumb=ImageOps.grayscale(thumb).convert('RGB')
        mid=cx if y==44 else cx+(90 if gray else -90)
        sheet.paste(thumb,(mid-thumb.width//2,y+(h-thumb.height)//2))
draw.text((18,1025),'Review brand recognition, focal point, copy and placement at full resolution.',fill='white',font_size=16)
draw.text((18,1054),'Source checks: '+('HOLD' if issues else 'No mismatch detected')+'   /   Visual approval required',fill='#f8cf85',font_size=16)
a.out.mkdir(parents=True,exist_ok=False)
sheet.save(a.out/'comparison.png')
r=dict(reference=sha(m['reference']),export=sha(m['export']),size=art.size,locks=locks,colors=samples,flags=issues,visual_review='required')
(a.out/'report.json').write_text(json.dumps(r,indent=2))
print(issues)
if issues:raise SystemExit(2)
