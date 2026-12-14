"""Build a reusable Cycles studio and render scene-linear product plates."""
import bpy as b, argparse, pathlib, math
from mathutils import Vector
p=argparse.ArgumentParser()
p.add_argument('folder',type=pathlib.Path)
p.add_argument('--glb',type=pathlib.Path)
p.add_argument('--width',type=int,default=1080)
p.add_argument('--height',type=int,default=1350)
p.add_argument('--samples',type=int,default=64)
p.add_argument('--frames',type=int,default=1)
p.add_argument('--arc',type=float,default=12)
p.add_argument('--transparent',action='store_true')
p.add_argument('--lens',type=float,default=72)
p.add_argument('--key',type=float,default=620)
p.add_argument('--rim',type=float,default=780)
p.add_argument('--fill',type=float,default=145)
a=p.parse_args()
if min(a.width,a.height,a.samples,a.frames,a.lens)<=0:raise ValueError('Invalid render settings')
a.folder.mkdir(parents=True,exist_ok=False)
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.device='CPU'
s.cycles.samples=a.samples
s.cycles.max_bounces=7
s.cycles.use_denoising=a.samples>=8
s.render.resolution_x=a.width
s.render.resolution_y=a.height
s.render.resolution_percentage=100
s.render.fps=24
s.frame_end=a.frames
s.render.film_transparent=a.transparent
s.render.image_settings.file_format='OPEN_EXR'
s.render.image_settings.color_depth='16'
s.render.image_settings.color_mode='RGBA'
s.world=b.data.worlds.new('Studio')
s.world.color=(.045,.05,.065)
def material(name,color,metal,rough):
    m=b.data.materials.new(name);m.use_nodes=True
    node=m.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value=(*color,1)
    node.inputs['Metallic'].default_value=metal
    node.inputs['Roughness'].default_value=rough
    return m
def aim(o,pt):o.rotation_euler=(Vector(pt)-o.location).to_track_quat('-Z','Y').to_euler()
if a.glb:
    if a.glb.suffix.lower()!='.glb':raise ValueError('Self-contained GLB required')
    b.ops.import_scene.gltf(filepath=str(a.glb.resolve()))
    for o in list(s.objects):
        if o.type in ('LIGHT','CAMERA'):b.data.objects.remove(o,do_unlink=True)
    objects=list(s.objects)
    coords=[o.matrix_world@Vector(c) for o in objects if o.type=='MESH' for c in o.bound_box]
    lo=Vector(map(min,zip(*coords)));hi=Vector(map(max,zip(*coords)))
    scale=2/max(hi-lo)
    pivot=b.data.objects.new('Preserve source proportions',None);s.collection.objects.link(pivot)
    for o in objects:
        if o.parent is None:o.parent=pivot
    pivot.scale=(scale,)*3
    pivot.location=(-scale*(lo.x+hi.x)/2,-scale*(lo.y+hi.y)/2,-scale*lo.z)
    mid=scale*(hi.z-lo.z)/2
else:
    mid=1
    b.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,location=(0,0,1))
    b.ops.object.shade_smooth()
    b.context.object.data.materials.append(material('Reflection control',(.38,.42,.5),.85,.15))
    b.ops.export_scene.gltf(filepath=str((a.folder/'control.glb').resolve()),export_format='GLB')
if not a.transparent:
    profile=[(-40,0)]+[(2+3*math.sin(i*math.pi/96),3-3*math.cos(i*math.pi/96)) for i in range(49)]+[(5,40)]
    mesh=b.data.meshes.new('Cyclorama')
    mesh.from_pydata([(x,y,z) for y,z in profile for x in (-40,40)],[],[(i,i+1,i+3,i+2) for i in range(0,len(profile)*2-2,2)])
    for poly in mesh.polygons:poly.use_smooth=True
    sweep=b.data.objects.new('Seamless sweep',mesh);s.collection.objects.link(sweep)
    mesh.materials.append(material('Graphite',(.035,.04,.05),.15,.36))
target=(0,0,mid)
for name,loc,w,h,energy,col in [('Key',(-3,-3,4),2,4,a.key,(1,.96,.89)),('Rim',(2.2,1,3),.38,4,a.rim,(.75,.85,1)),('Fill',(3,-4,2),3,3,a.fill,(1,1,1))]:
    b.ops.object.light_add(type='AREA',location=loc);q=b.context.object;q.name=name
    q.data.shape='RECTANGLE';q.data.size=w;q.data.size_y=h;q.data.energy=energy;q.data.color=col;aim(q,target)
b.ops.object.camera_add()
cam=b.context.object;s.camera=cam;cam.data.lens=a.lens
distance=3.25*a.lens/36*max(a.width/a.height,a.height/a.width)
for frame in range(1,a.frames+1):
    t=(frame-1)/max(1,a.frames-1)
    theta=math.radians(a.arc)*(t*t*(3-2*t)-.5) if a.frames>1 else 0
    cam.location=(distance*math.sin(theta),-distance*math.cos(theta),mid+.19*distance)
    aim(cam,target)
    cam.keyframe_insert(data_path='location',frame=frame)
    cam.keyframe_insert(data_path='rotation_euler',frame=frame)
s.render.filepath=str(a.folder.resolve())+'/plate-'
b.ops.file.pack_all()
b.ops.wm.save_as_mainfile(filepath=str((a.folder/'studio.blend').resolve()))
b.ops.render.render(animation=True)
