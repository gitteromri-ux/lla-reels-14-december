"""Word evidence and cue alignment. Never change locked copy from ASR output."""
import argparse,difflib,json,pathlib,re,unicodedata
import pysubs2
from faster_whisper import WhisperModel
p=argparse.ArgumentParser()
p.add_argument("media")
p.add_argument("out",type=pathlib.Path)
p.add_argument("--model",default="whisper-small")
p.add_argument("--language")
p.add_argument("--script",type=pathlib.Path)
p.add_argument("--captions")
a=p.parse_args()
m=WhisperModel(a.model,device="cpu",compute_type="int8",cpu_threads=2)
seg,info=m.transcribe(a.media,language=a.language,word_timestamps=True,beam_size=5)
w=[dict(text=x.word.strip(),start=float(x.start),end=float(x.end),confidence=float(x.probability)) for s in seg for x in (s.words or [])]
def words(t):return re.findall(r"\w+",unicodedata.normalize("NFC",t).casefold())
actual=[(q,x) for x in w for q in words(x["text"])]
def compare(expected):
    seq=difflib.SequenceMatcher(None,expected,[x[0] for x in actual],autojunk=False)
    return [dict(issue=o,expected=expected[i:j],heard=[q for q,x in actual[k:l]],around=actual[min(k,len(actual)-1)][1]["start"] if actual else None) for o,i,j,k,l in seq.get_opcodes() if o!="equal"]
r=dict(language=info.language,words=w,low_confidence=[i for i,x in enumerate(w) if x["confidence"]<.8],status="Human verification required")
if a.script:r["script_diff"]=compare(words(a.script.read_text()))
if a.captions:
    cues=[c for c in pysubs2.load(a.captions) if not c.is_comment]
    expected=[q for c in cues for q in words(c.plaintext)]
    r["caption_diff"]=compare(expected)
    r["cue_review"]=[]
    last=idx=0
    for n,c in enumerate(cues):
        start,end=c.start/1000,c.end/1000
        count=len(words(c.plaintext))
        if start<last or end<=start or len(c.plaintext)/max(.001,end-start)>18:r["cue_review"].append([n+1,"overlap, duration or reading speed"])
        if not r["caption_diff"] and count:
            delta=[round(start-actual[idx][1]["start"],3),round(end-actual[idx+count-1][1]["end"],3)]
            if max(map(abs,delta))>.15:r["cue_review"].append([n+1,"boundary delta (s)",delta])
        last=end
        idx+=count
with a.out.open("x") as f:json.dump(r,f,ensure_ascii=False,indent=2)
print(len(w),"words",info.language,"review:",{k:len(r[k]) for k in r if k.endswith(("diff","review","confidence"))})
if not w or any(r.get(k) for k in ("script_diff","caption_diff","cue_review","low_confidence")):raise SystemExit(2)
