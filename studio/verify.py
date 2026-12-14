"""Self-contained local regression checks. Does not access the network or upload media."""
import tempfile,pathlib,sys,subprocess,json,os
scripts=pathlib.Path(__file__).resolve().parent
def run(*args):subprocess.run(list(map(str,args)),check=True)
def read(f):return json.loads(f.read_text())
def check(ok,label):
    if not ok:raise RuntimeError(label)
    print('PASS:',label,flush=True)
def tool(name,*args):run(sys.executable,scripts/(name+'.py'),*args)
with tempfile.TemporaryDirectory() as td:
    d=pathlib.Path(td)
    clip=d/'calibration.mp4'
    run('ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=320x180:d=0.5:r=24','-f','lavfi','-i','color=c=cyan:s=320x180:d=0.5:r=24','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0','-c:v','libx264',clip)
    b=d/'board.csv'; t=d/'retention.csv'
    b.write_text('start,end,role,source\n0,0.5,promise,red\n0.5,1,proof,cyan\n')
    t.write_text('second,percent\n0,100\n0.25,95\n0.6,70\n1,75\n')
    tool('benchmark',clip,d/'ref')
    tool('benchmark',clip,d/'cut','--reference',d/'ref/benchmark.json','--beats',b,'--retention',t)
    r=read(d/'cut/benchmark.json')
    check([x['frame'] for x in r['cuts']]==[12] and r['promise_to_proof_s']==.5,'frame 12 and proof delay')
    check(not any(r['delta_vs_reference'].values()),'self comparison')
    check(r['observed_declines'][0]['delta_pp']==-25 and r['observed_declines'][0]['cuts']==[.5] and r['observed_rises'][0]['delta_pp']==5,'synthetic retention alignment')
    edits=d/'edit.csv'
    edits.write_text(f'path,in_frame,out_frame,role\n{clip},12,24,proof\n{clip},2,10,promise\n')
    tool('turnover',edits,d/'nle','--fps',24)
    res=read(d/'nle/roundtrip.json')
    check(len(res)==3 and all(v==[[12,12],[2,8]] for v in res.values()),'OTIO XML EDL')
    for phase in ('normal','inverted'):
        dest=d/(phase+'.json')
        stem=d/(phase+'.wav')
        run('ffmpeg','-v','error','-f','lavfi','-i',r'aevalsrc=0.5*sin(2*PI*600*t)*exp(-50*mod(t\,0.5)):s=44100:d=12','-af','pan=stereo|c0=c0|c1='+('c0' if phase=='normal' else '-1*c0'),stem)
        tool('score',stem,dest,'--fps',24)
        data=read(dest)
        if phase=='normal':check(abs(data['estimated_bpm']-120)<1 and not data['check_mono_loss_s'],'120 BPM control')
        else:check(len(data['check_mono_loss_s'])>=20,'opposite polarity')
    for h in (1350,1920):
        layout=dict(size=[1080,h],frames=3,placement='synthetic geometry control',safe=[60,100,1020,h-100],ui=[[900,600,1080,h]],required=['cta','caption'])
        good={'protect:face':[320,200,710,590],'cta':[150,920,810,1010],'caption':[110,660,820,785]}
        bad={**good,'caption':[30,550,950,980]}
        layout['samples']=[good,bad,bad]
        path=d/f'layout{h}.json'
        out=d/f'flags{h}.json'
        path.write_text(json.dumps(layout))
        status=subprocess.run([sys.executable,str(scripts/'bounds.py'),str(path),str(out)]).returncode
        flags=read(out)['inclusive_ranges']
        check(status==2 and len(flags)==4 and all(v==[[1,2]] for v in flags.values()),f'1080x{h} four overlap types')
        layout['samples']=[good]*3
        path.write_text(json.dumps(layout))
        tool('bounds',path,d/f'fixed{h}.json')
        check(h>0 and not read(d/f'fixed{h}.json')['inclusive_ranges'],f'1080x{h} correction')
