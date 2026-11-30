import bpy
from pathlib import Path
from mathutils import Vector
out=Path('build/blender-motion');out.mkdir(exist_ok=True);bpy.ops.wm.open_mainfile(filepath='build/interaction/office.blend');s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=False;s.render.use_persistent_data=True;s.render.resolution_percentage=100;s.render.resolution_x=640;s.render.resolution_y=640;s.render.image_settings.file_format='PNG';s.render.fps=24;s.frame_start=1;s.frame_end=97;c=s.camera;c.location=(1.2,3.0,2.1);c.rotation_euler=(Vector((-1.8,1.8,.9))-c.location).to_track_quat('-Z','Y').to_euler();c.data.type='ORTHO';c.data.ortho_scale=3.1;s.render.filepath=str(out.resolve()/'frame-');bpy.ops.render.render(animation=True)
