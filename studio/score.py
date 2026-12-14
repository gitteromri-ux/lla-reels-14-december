"""Extract a cue grid from a rights-cleared music stem, not a flattened dialogue mix."""
import argparse,subprocess,numpy as np,librosa,json,pathlib
p=argparse.ArgumentParser()
p.add_argument('stem',type=pathlib.Path)
p.add_argument('out',type=pathlib.Path)
p.add_argument('--fps',type=float,required=True)
p.add_argument('--cuts',type=pathlib.Path)
a=p.parse_args()
if a.fps<=0:raise ValueError('fps')
rate=22050
x=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(a.stem.resolve()),'-map','0:a:0','-ac','2','-ar',str(rate),'-f','f32le','-']),dtype='<f4').reshape(-1,2)
mono=x.mean(axis=1)
hop=256
strength=librosa.onset.onset_strength(y=mono,sr=rate,hop_length=hop)
tempo,frames=librosa.beat.beat_track(onset_envelope=strength,sr=rate,hop_length=hop)
beats=[round(float(f*hop/rate),4) for f in frames]
def power(y):return 10*np.log10(1e-12+np.mean(y*y))
drop=[]
for i in range(0,len(x),rate//2):
    y=x[i:i+rate//2]
    if power(y)>-55 and power(y.mean(axis=1))-power(y)<-6:drop.append(round(i/rate,3))
r={'estimated_bpm':float(np.asarray(tempo).reshape(-1)[0]) if len(beats)>=4 else None,'beat_s':beats,'nearest_frame':[round(t*a.fps) for t in beats],'check_mono_loss_s':drop,'limits':'Music-only grid. Check downbeat, half-time, sync origin and tempo changes by ear. Never quantize speech.'}
if a.cuts and beats:
    r['cut_minus_nearest_beat_ms']=[round(1000*(c['s']-min(beats,key=lambda b:abs(c['s']-b)))) for c in json.loads(a.cuts.read_text())['cuts']]
with a.out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
print(r['estimated_bpm'],len(beats),'beats;',len(drop),'mono warnings')
