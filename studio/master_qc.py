"""Export triage. Never certifies editorial quality."""
import argparse,hashlib,json,math,pathlib,re,statistics,subprocess
from fractions import Fraction
p=argparse.ArgumentParser()
p.add_argument("file",type=pathlib.Path)
p.add_argument("out",type=pathlib.Path)
p.add_argument("--target",type=float,default=-14)
p.add_argument("--compare",type=pathlib.Path)
p.add_argument("--size")
p.add_argument("--seconds",type=float)
a=p.parse_args()
d=a.out
d.mkdir(parents=True,exist_ok=False)
def sha(f):
    with f.open("rb") as x:return hashlib.file_digest(x,"sha256").hexdigest()
def dump(name,obj):(d/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False))
src=str(a.file.resolve())
m=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",src]))
dump("probe.json",m)
v=next(s for s in m["streams"] if s["codec_type"]=="video")
audio=next((s for s in m["streams"] if s["codec_type"]=="audio"),None)
duration=float(v.get("duration",m["format"]["duration"]))
frame=1/float(Fraction(v["avg_frame_rate"]))
size=f'{v["width"]}x{v["height"]}'
flags=[]
r=dict(sha256=sha(a.file),seconds=duration,size=size,review=flags,status="HOLD: editorial and independent reviews required")
if a.compare and sha(a.compare)!=r["sha256"]:flags.append("delivery hash mismatch")
if a.size and size!=a.size:flags.append("wrong dimensions")
if a.seconds and abs(duration-a.seconds)>frame:flags.append("duration")
cmd=["ffmpeg","-nostdin","-hide_banner","-nostats","-xerror","-i",src,"-filter_complex_threads","2","-filter_complex",
     "[0:v:0]blackdetect=d=0.05:pix_th=0.10,freezedetect=n=-60dB:d=1,split=3[x][y][z];[x]select='eq(n,0)+gt(scene,0.3)',showinfo[c];[y]fps=2,scale=270:-2,tile=8x6[t];[z]fps=1,scale=360:-2,tile=4x4[u]",
     "-map","[c]"]
if audio:
    cmd+=["-map","0:a:0","-af","silencedetect=n=-45dB:d=0.4,loudnorm=print_format=json"]
    if "duration" in audio:
        r["av_delta_s"]=round(float(audio["duration"])-duration,5)
        if abs(r["av_delta_s"])>max(frame,.05):flags.append("A/V length")
    if abs(float(audio.get("start_time",0))-float(v.get("start_time",0)))>frame:flags.append("A/V offset")
else:flags.append("no audio")
cmd+=["-f","null","-"]
for label,name in [("[t]","contact"),("[u]","phone")]:
    cmd+=["-map",label,"-fps_mode","vfr","-q:v","2",str(d/(name+"-%04d.jpg"))]
with (d/"decode.log").open("w") as log:subprocess.run(cmd,stderr=log,check=True)
s=(d/"decode.log").read_text()
for event in ["black_start","black_end","freeze_start","freeze_end","silence_start","silence_end"]:
    r[event]=[float(x) for x in re.findall(event+r":\s*([0-9.e+-]+)",s)]
    if r[event] and event.endswith("start"):flags.append(event)
cuts=[float(x) for x in re.findall(r"pts_time:\s*([\d.e+-]+)",s)][1:]
r["scene_candidates_s"]=cuts
r["median_shot_s"]=round(statistics.median(b-c for c,b in zip([0]+cuts,cuts+[duration])),3)
for name,rate,tiles in [("contact",2,48),("phone",1,16)]:
    r[name]=len(list(d.glob(name+"-*.jpg")))
    if r[name]<max(1,math.ceil(int(duration*rate+.5)/tiles)):flags.append(name+" coverage")
if audio:
    data=json.loads(re.search(r'\{\s*"input_i"[^}]*\}',s).group())
    r.update(LUFS=data["input_i"],dBTP=data["input_tp"],LRA=data["input_lra"],target=a.target)
    if not math.isfinite(float(r["LUFS"])) or abs(float(r["LUFS"])-a.target)>.5:flags.append("loudness")
    if not float(r["dBTP"])<=-1:flags.append("peak")
dump("report.json",r)
print(json.dumps(r))
if flags:raise SystemExit(2)
