"""Arrange this project in millimetres. The studio supplies the Blender primitives."""
PART = ROOT / "parts" / "oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides"


def arrange(**kwargs):
    from mathutils import Matrix
    def installed(file, factor, transform=Matrix.Identity(4), subset=None):
        with bpy.data.libraries.load(str(file),link=False) as (src,dst):
            dst.scenes = [subset or src.scenes[0]]
        origin=dst.scenes[0]
        bpy.context.window.scene=origin
        bpy.context.view_layer.update()
        poses = [(item,item.matrix_world.copy()) for item in origin.objects]
        bpy.context.window.scene=scene
        for item,pose in poses:
            if item.type!="MESH" or item.hide_render or "floor" in item.name.lower():
                continue
            clone=item.copy()
            clone.parent=None
            scene.collection.objects.link(clone)
            clone.matrix_world=transform @ Matrix.Scale(factor,4) @ pose
        bpy.data.scenes.remove(origin)
    installed(PART/"assembly/render/assembly.blend",1000)
    bench(318,-27)
    for x in (-60,60):
        for y in (-60,60):
            disc("Foot","black",(x,y,-14),6,22,bevel=.6)
            hardware("bolt30",(x,y,3))
    disc("Turntable foot","nickel",(0,0,8),24,10,bevel=.8)
    box("Rotating arm","teal",(11,0,16),(72,14,6),1.3)
    for x in (-15,15):
        hardware("bolt25",(x,0,19))
    disc("Grip","dark",(38,0,33),6.8,28,bevel=.8)
    disc("Index","yellow",(38,0,47),3,.4)
    camera(312,(0,0,9),(.63,-1.32,1.31))
