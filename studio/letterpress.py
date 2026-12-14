"""One-direction display run in the exact approved face. Output transparent PNG and SVG paths."""
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
import uharfbuzz as hb, skia, argparse, pathlib,json,hashlib
p=argparse.ArgumentParser()
p.add_argument('font',type=pathlib.Path)
p.add_argument('text')
p.add_argument('out',type=pathlib.Path)
p.add_argument('--size',type=float,required=True)
p.add_argument('--width',type=int,required=True)
p.add_argument('--height',type=int,required=True)
p.add_argument('--x',type=float,required=True)
p.add_argument('--baseline',type=float,required=True)
p.add_argument('--direction',choices=['ltr','rtl'],default='ltr')
p.add_argument('--tracking',type=float,default=0)
p.add_argument('--color',default='ffffff')
a=p.parse_args()
if not a.text.strip() or '\n' in a.text or len(a.color)!=6 or a.size<=0:raise ValueError('One nonempty line, positive size and six-digit hex color required')
raw=a.font.read_bytes()
tt=TTFont(a.font)
if 'fvar' in tt:raise ValueError('Supply an approved static font instance')
font=hb.Font(hb.Face(raw));hb.ot_font_set_funcs(font)
buf=hb.Buffer();buf.add_str(a.text);buf.guess_segment_properties();buf.direction=a.direction
hb.shape(font,buf,{'kern':True,'liga':True})
scale=a.size/font.face.upem
gs=tt.getGlyphSet();names=tt.getGlyphOrder()
ids=[g.codepoint for g in buf.glyph_infos]
if 0 in ids:raise ValueError('Missing glyph; fallback disabled')
advance=sum(t.x_advance*scale for t in buf.glyph_positions)+a.tracking*(len(ids)-1)
x=a.x-(advance if a.direction=='rtl' else 0)
surface=skia.Surface(a.width,a.height);canvas=surface.getCanvas();canvas.clear(0)
paint=skia.Paint(AntiAlias=True,Color=0xff000000+int(a.color,16))
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{a.width}" height="{a.height}" fill="#{a.color}">']
from fontTools.pens.basePen import BasePen
class Pen(BasePen):
    def _moveTo(self,t):path.moveTo(*t)
    def _lineTo(self,t):path.lineTo(*t)
    def _curveToOne(self,u,v,w):path.cubicTo(*u,*v,*w)
    def _qCurveToOne(self,u,v):path.quadTo(*u,*v)
    def _closePath(self):path.close()
for i,pos in zip(ids,buf.glyph_positions):
    glyph=gs[names[i]];path=skia.Path()
    glyph.draw(Pen(gs))
    left=x+pos.x_offset*scale;y=a.baseline-pos.y_offset*scale
    if not path.isEmpty():
        r=path.computeTightBounds()
        if left+r.left()*scale<0 or left+r.right()*scale>a.width or y-r.bottom()*scale<0 or y-r.top()*scale>a.height:raise ValueError('Ink outside canvas; revise composition')
        canvas.save();canvas.translate(left,y);canvas.scale(scale,-scale);canvas.drawPath(path,paint);canvas.restore()
        pen=SVGPathPen(gs);glyph.draw(pen)
        svg.append(f'<path transform="translate({left} {y}) scale({scale} {-scale})" d="{pen.getCommands()}"/>')
    x+=pos.x_advance*scale+a.tracking
a.out.mkdir(parents=True,exist_ok=False)
surface.makeImageSnapshot().save(str(a.out/'ink.png'),skia.kPNG)
(a.out/'ink.svg').write_text('\n'.join(svg+['</svg>']))
(a.out/'run.json').write_text(json.dumps(dict(text=a.text,glyphs=ids,advance=advance,font_sha256=hashlib.sha256(raw).hexdigest()),ensure_ascii=False))
print(len(ids),advance)
