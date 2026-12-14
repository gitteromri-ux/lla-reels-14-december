"""Draft foreground mattes for occlusion previews. Preserve soft alpha and source timestamps."""
import argparse,cv2,av,mediapipe as mp,numpy as np,pathlib,json
p=argparse.ArgumentParser()
p.add_argument('input')
p.add_argument('out',type=pathlib.Path)
p.add_argument('--model',default='models/portrait.tflite')
p.add_argument('--max-frames',type=int)
p.add_argument('--floor',type=float,default=.12,help='Transparent below this confidence; 0 preserves raw mask')
a=p.parse_args()
if not 0<=a.floor<.5:raise ValueError('floor')
a.out.mkdir(parents=True,exist_ok=False)
opt=mp.tasks.vision.ImageSegmenterOptions(base_options=mp.tasks.BaseOptions(model_asset_path=a.model),output_confidence_masks=True)
records=[]
with mp.tasks.vision.ImageSegmenter.create_from_options(opt) as seg,av.open(a.input) as media:
    for i,f in enumerate(media.decode(video=0)):
        if a.max_frames and i>=a.max_frames:break
        image=f.to_ndarray(format='rgb24')
        result=seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(image)))
        alpha=np.clip(1-result.confidence_masks[0].numpy_view().squeeze(),0,1)
        alpha=np.clip((alpha-a.floor)/(1-2*a.floor),0,1)
        name=f'{i:07d}.png'
        assert cv2.imwrite(str(a.out/name),np.round(alpha*65535).astype(np.uint16))
        if i==0:
            for bg in [0,255]:
                edge=image*alpha[:,:,None]+bg*(1-alpha[:,:,None])
                assert cv2.imwrite(str(a.out/f'check-{bg}.png'),cv2.cvtColor(edge.astype('uint8'),cv2.COLOR_RGB2BGR))
            preview=image*alpha[:,:,None]+np.array([30,80,200])*(1-alpha[:,:,None])
            assert cv2.imwrite(str(a.out/'edge-preview.png'),cv2.cvtColor(preview.astype('uint8'),cv2.COLOR_RGB2BGR))
        area=float((alpha>.5).mean())
        records.append(dict(mask=name,source_s=f.time,coverage=round(area,5),review=area<.01 or area>.99 or bool(i and abs(area-records[-1]['coverage'])>.08)))
if not records:raise ValueError('Empty source')
(a.out/'index.json').write_text(json.dumps(records,indent=2))
print(len(records),'masks',sum(r['review'] for r in records),'coverage warnings')
