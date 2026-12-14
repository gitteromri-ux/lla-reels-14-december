"""Cuts-only offline from locked source frames. Test every serialized V1 edit."""
import argparse,csv,json,pathlib,subprocess,opentimelineio as ot
from fractions import Fraction
p=argparse.ArgumentParser()
p.add_argument('csv')
p.add_argument('out',type=pathlib.Path)
p.add_argument('--fps',type=int,required=True,choices=[24,25,30,50,60])
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
def tr(start,length):return ot.opentime.TimeRange(ot.opentime.RationalTime(start,a.fps),ot.opentime.RationalTime(length,a.fps))
timeline=ot.schema.Timeline(name='GiTA approved selects')
track=ot.schema.Track(name='V1',kind=ot.schema.TrackKind.Video)
timeline.tracks.append(track)
sources={}
with open(a.csv,encoding='utf-8-sig') as f:
    for i,r in enumerate(csv.DictReader(f)):
        media=pathlib.Path(r['path']).resolve(strict=True)
        if media not in sources:
            s=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(media)]))['streams'][0]
            if any(Fraction(s[k])!=a.fps for k in ('avg_frame_rate','r_frame_rate')) or s.get('tags',{}).get('timecode','00:00:00:00')!='00:00:00:00':raise ValueError('Use matching zero-based CFR proxies; retain separate source TC map')
            sources[media]=int(s['nb_frames'])
        x,y=int(r['in_frame']),int(r['out_frame'])
        if not 0<=x<y<=sources[media]:raise ValueError('Invalid range: '+str(r))
        ref=ot.schema.ExternalReference(target_url=media.as_uri(),available_range=tr(0,sources[media]))
        clip=ot.schema.Clip(name=media.name,media_reference=ref,source_range=tr(x,y-x))
        clip.metadata['beat']=r['role']
        track.append(clip)
def sig(t):return [(int(c.source_range.start_time.to_frames(a.fps)),int(c.source_range.duration.to_frames(a.fps))) for c in t.find_clips()]
expected=sig(timeline)
if not expected:raise ValueError('Empty cut')
result={}
for suffix,adapter in [('otio','otio_json'),('xml','fcp_xml'),('edl','cmx_3600')]:
    path=str(a.out/('selects.'+suffix))
    ot.adapters.write_to_file(timeline,path,adapter_name=adapter)
    back=ot.adapters.read_from_file(path,adapter_name=adapter,**({'rate':a.fps} if suffix=='edl' else {}))
    if sig(back)!=expected:raise ValueError('Time mismatch: '+suffix)
    result[suffix]=sig(back)
(a.out/'roundtrip.json').write_text(json.dumps(result,indent=2))
print('V1 source in + duration in frames:',result)
