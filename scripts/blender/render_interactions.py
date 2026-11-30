import bpy,sys,os
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1:][0]);bpy.ops.wm.open_mainfile(filepath=str((out/'office.blend').resolve()));scene=bpy.context.scene;scene.frame_set(25);scene.render.engine='CYCLES';scene.cycles.samples=int(os.environ.get("OFFICE_RENDER_SAMPLES","12"));scene.cycles.use_denoising=False;scene.render.resolution_percentage=100;cam=scene.camera
for name,pos,target,scale,w,h in [('office',(18,-25,19),(0,0,.65),21.8,1280,900),('leo',(1.2,3.0,2.1),(-1.8,1.8,.9),3.1,900,900),('sofia',(-3.0,3.8,2.2),(-5.25,2,.9),3.1,900,900)]:
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
