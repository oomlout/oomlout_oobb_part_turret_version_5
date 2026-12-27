"""OOBB tabletop studio. Run in Blender with working_showcase.py."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Euler

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "showcase"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = .001
scene.render.engine = "CYCLES"
scene.cycles.samples = 28
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 5
scene.cycles.transparent_max_bounces = 8
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 94
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = "//in-use.jpg"
scene.render.use_file_extension = True
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world = bpy.data.worlds.new("Window fill")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[1].default_value = .48
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == kind
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError, ValueError):
        pass

def colour(code):
    rgb = [int(code[i:i+2], 16)/255 for i in (0,2,4)]
    return (*(v / 12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb), 1)

palette = dict(teal="00B1B7", black="191C20", steel="B4BDC3", dark="394452",
               brass="C99452", oak="C78C55", white="ECE8DC", ink="11212B",
               mat="2A494D", line="527172", copper="BE5829", wire="DD6943",
               blue="3D68AB", red="BE3024", pcb="146454", yellow="FEC601",
               rubber="22252B", paper="E1DACA", glass="113146", nickel="E1DBD2")
materials = {}
for key,value in palette.items():
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    mat.diffuse_color = colour(value)
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = colour(value)
    shader.inputs["Roughness"].default_value = .4
    if key in ("steel","brass","nickel","copper"):
        shader.inputs["Metallic"].default_value = .86
        shader.inputs["Roughness"].default_value = .28
    if key == "glass":
        shader.inputs["Roughness"].default_value = .16
    if key == "oak":
        uv = tree.nodes.new("ShaderNodeTexCoord")
        scale = tree.nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (4,115,28)
        tex = tree.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 4
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = colour("995D38")
        ramp.color_ramp.elements[1].color = colour("F1CA90")
        for src,slot,dst,idx in [(uv,"Generated",scale,0),(scale,0,tex,0),
                                 (tex,0,ramp,0),(ramp,0,shader,"Base Color")]:
            tree.links.new(src.outputs[slot],dst.inputs[idx])
    materials[key] = mat

def setup(obj, name, shade, pos, rot, bevel=0):
    obj.name = name
    obj.location = pos
    obj.rotation_euler = Euler([math.radians(x) for x in rot])
    obj.data.materials.clear()
    obj.data.materials.append(materials[shade])
    if bevel:
        mod = obj.modifiers.new("Rounded edges","BEVEL")
        mod.width = bevel
        mod.segments = 4
        mod.harden_normals = True
        obj.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return obj

def box(name, shade, pos, size, bevel=0, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return setup(obj,name,shade,pos,rot,bevel)

def disc(name, shade, pos, radius, depth, rot=(0,0,0), sides=64, bevel=0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides,radius=radius,depth=depth)
    return setup(bpy.context.object,name,shade,pos,rot,bevel)

def loop(name, shade, pos, radius, tube, rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=tube,major_segments=96,minor_segments=16)
    return setup(bpy.context.object,name,shade,pos,rot)

def cable(name, shade, pts, radius):
    curve = bpy.data.curves.new(name,"CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 24
    curve.bevel_depth = radius
    curve.bevel_resolution = 5
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(pts)-1)
    for point,coord in zip(spline.bezier_points,pts):
        point.co = coord
        point.handle_left_type = point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name,curve)
    scene.collection.objects.link(obj)
    curve.materials.append(materials[shade])
    return obj

def mesh(path, shade="teal", pos=(0,0,0), rot=(0,0,0), seat=False, name=None):
    file = ROOT / path
    if not file.is_file():
        raise FileNotFoundError(file)
    bpy.ops.wm.stl_import(filepath=str(file))
    obj = bpy.context.object
    setup(obj,name or file.parent.name[-45:]+" / "+file.stem,shade,pos,rot)
    if seat:
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        obj.location.z += pos[2] - min(v.z for v in corners)
        for a in [0,1]:
            obj.location[a] += pos[a] - (min(v[a] for v in corners)+max(v[a] for v in corners))/2
    obj["source"] = file.relative_to(ROOT).as_posix()
    return obj

def hardware(code, point, rot=(0,0,0), shade="steel"):
    """Place OOMP glTF in mm. Point is bolt seat, flush top for countersinks or nut base."""
    from mathutils import Matrix
    file = DEST/"models"/(code+".glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(file))
    nodes = set(bpy.data.objects)-before
    origin = 0
    for prefix in ("cs","cap","bolt"):
        if code.startswith(prefix):
            origin = int(code[len(prefix):])
    basis = (Matrix.Translation(Vector(point)) @ Euler([math.radians(v) for v in rot]).to_matrix().to_4x4()
             @ Matrix.Translation((0,0,-origin)))
    bpy.context.view_layer.update()
    poses = [(node,basis @ node.matrix_world) for node in nodes if node.type=="MESH"]
    if not poses:
        raise ValueError(file)
    for node,pose in poses:
        node.parent = None
        node.matrix_world = pose
        node.name = code
        node["source"] = "models/"+file.name
        if shade:
            node.data.materials.clear()
            node.data.materials.append(materials[shade])
    for node in nodes:
        if node.type!="MESH":
            bpy.data.objects.remove(node,do_unlink=True)
    bpy.context.view_layer.update()
    if any(max(node.dimensions) > 500 or max(node.dimensions)<1 for node,_ in poses):
        raise ValueError(f"Check mm import scale for {file}")

def bench(span, floor=0, pad=True):
    s = span/200
    box("Oak worktop","oak",(0,0,floor-12*s),(span*4,span*4,20*s),s)
    if pad:
        box("Cutting mat","mat",(0,0,floor-1*s),(span*1.36,span*.79,s*2),s*.9)
        for i in range(-13,14):
            box("Grid","line",(i*10*s,0,floor+.002*s),(.16*s,152*s,.01*s))
        for i in range(-7,8):
            box("Grid","line",(0,i*10*s,floor+.002*s),(260*s,.16*s,.01*s))
    else:
        box("Linen surface","paper",(0,0,floor-1*s),(span*1.25,span*.74,s*2),s*.88)

def tools(span, floor=0):
    s = span/200
    box("Steel rule","steel",(-70*s,56*s,floor+.55*s),(114*s,12*s,1.1*s),.45*s)
    for i in range(87):
        length = (4.7 if i%5==0 else 2.1)*s
        box("Graduation","ink",((-105+i)*s,50*s+length/2,floor+1.13*s),(.14*s,length,.04*s))
    for a,b,r,c in [(-94,-66,3,"black"),(-66,-62,3.1,"yellow"),(-62,-53,2.6,"black"),(-53,-40,.93,"steel")]:
        disc("Driver",c,((a+b)*.5*s,-47*s,floor+3*s),r*s,(b-a)*s,(0,90,0),bevel=.22*s)

def camera(span, focus, eye=(.8,-1.35,1.26)):
    def aim(obj,offset):
        obj.location = Vector(focus)+Vector(offset)*span
        obj.rotation_euler = (-Vector(offset)).to_track_quat("-Z","Y").to_euler()
        scene.collection.objects.link(obj)
    cam = bpy.data.objects.new("Workshop view",bpy.data.cameras.new("Workshop view"))
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = span
    cam.data.clip_end = span*15
    aim(cam,eye)
    for name,offset,energy,size,tint in [
        ("Window",(-.78,-.65,1.16),24,1.00,(1,.93,.83)),
        ("Skylight",(.85,.2,.78),11,.72,(.76,.88,1)),
        ("Back edge",(-.22,1.05,.75),19,.65,(1,.97,.9))]:
        light = bpy.data.lights.new(name,"AREA")
        light.energy = energy*span**2
        light.color = tint
        light.shape = "DISK"
        light.size = size*span
        aim(bpy.data.objects.new(name,light),offset)

if __name__ == "__main__":
    import runpy
    runpy.run_path(str(DEST/"setup.py"),init_globals=dict(globals()))["arrange"]()
    if scene.camera is None:
        raise RuntimeError("Missing camera")
    bpy.context.preferences.filepaths.save_version = 0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.clip_end = 100000
                area.spaces.active.shading.color_type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST/"workshop.blend"),compress=True)
    bpy.ops.render.render(write_still=True)
