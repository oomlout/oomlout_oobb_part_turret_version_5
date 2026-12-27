"""Arrange this project in millimetres. The studio supplies the Blender primitives."""
PART = ROOT / "parts" / "oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides"


ASSETS = ROOT / "showcase/models"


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
    bench(292,-28.2)
    for x in (-60,60):
        for y in (-60,60):
            hardware("spacer20",(x,y,-23),shade="black")
            hardware("bolt30",(x,y,3))
            hardware("nut6",(x,y,-28.2))
    # Five 6 mm circle plates lift the entire moving strip above the guide housings.
    for level in range(5):
        mesh(ASSETS/"circle.stl","dark" if level%2 else "teal",(0,0,3+6*level))
    mesh(ASSETS/"crank.stl","yellow",(15,0,33),(0,0,90))
    for x in (-15,15):
        hardware("bolt50",(x,0,39))
        hardware("nut6",(x,0,-8.2))
    mesh(ASSETS/"grip.stl","teal",(45,0,39))
    hardware("bolt40",(45,0,69))
    hardware("nut6",(45,0,27.8))
    camera(279,(0,0,12),(.72,-1.4,1.19))
