"""Generate the per-size OOBB assembly books, viewer, inventory and catalogue."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
import trimesh
import yaml
from PIL import Image
from trimesh.transformations import rotation_matrix, translation_matrix

from presentation import assembly_booklet, assembly_viewer
from turret_cad import export_mesh, get_parameters
from working_oomp_populate import catalogue_records


ROOT = Path(__file__).resolve().parent
PROJECT_URL = "https://github.com/oomlout/oomlout_oobb_part_turret_version_5"


def define_inventory(**kwargs):
    count = kwargs["guide_count"]
    joint = kwargs["joint_length"]
    face = kwargs["face_length"]
    joining = kwargs["joining_length"]
    # Verified local OOMP records. The Ø14 washer is a project-specified dimension.
    parts = {
        "frame": {
            "name": "Plate",
            "quantity": 1,
            "entry": "assembled_frame();",
        },
        "rotor": {
            "name": "Disc",
            "quantity": 1,
            "entry": "assembled_disc();",
        },
        "upper": {
            "name": "Upper housing",
            "quantity": count,
            "entry": "clamp_half();",
        },
        "lower": {
            "name": "Lower housing",
            "quantity": count,
            "entry": "clamp_half(lower=true);",
        },
        "bearing": {
            "name": "606 bearing",
            "quantity": 3*count,
            "entry": "roller();",
            "id": "hardware_bearing_600_series_606_size_6_mm_id_17_mm_od_6_mm_depth",
        },
        "washer": {
            "name": "M6 washer Ø14",
            "quantity": 4*count,
            "entry": "interface_washer();",
            "id": "M6 ID6 OD14 thickness1.5 mm",
        },
        "face_bolt": {
            "name": f"M6 × {face:g} hex bolt",
            "quantity": 2*count,
            "entry": "face_axle_bolt();",
            "id": f"hardware_set_screw_m6_{face:g}_mm_length",
        },
        "joining_screw": {
            "name": f"M3 × {joining:g} countersunk screw",
            "quantity": 2*count,
            "entry": "joining_screw();",
            "id": f"hardware_screw_countersunk_hex_head_black_m3_diameter_{joining:g}_mm_length",
        },
        "joining_nut": {
            "name": "M3 nut",
            "quantity": 2*count,
            "entry": "joining_nut();",
            "id": "hardware_nut_m3",
        },
        "joint_bolt": {
            "name": f"M6 × {joint:g} hex bolt",
            "quantity": count,
            "entry": "m6_bolt();",
            "id": f"hardware_set_screw_m6_{joint:g}_mm_length",
        },
        "nut": {
            "name": "M6 nut",
            "quantity": 3*count,
            "entry": "m6_nut();",
            "id": "hardware_nut_m6",
        },
    }
    for key, part in parts.items():
        part["key"] = key
        identity = part.setdefault("id",kwargs["part_id"]+"/"+key)
        if identity.startswith("hardware_"):
            from oomp import hex_to_base36
            digest = hashlib.md5(identity.encode()).hexdigest()
            code = hex_to_base36(digest[:6])
            repo = "oomp_bearing_version_5" if key=="bearing" else "oomp_hardware_bolt_version_5"
            if key == "joining_screw":
                repo = "oomp_hardware_screw_version_5"
            part.update({
                "md5_6_alpha": code,
                "short_url": "https://oom.lt/a/"+code,
                "short_label": "oom.lt/a/"+code,
                "identity_source": f"https://github.com/oomlout/{repo}/tree/main/parts/{identity}",
            })
    return parts


def assembly_instances(**kwargs):
    p = kwargs["parameters"]
    stage = kwargs["stage"]
    items = []
    def move(x=0,y=0,z=0):
        return translation_matrix([x,y,z])
    def turn(angle,axis):
        return rotation_matrix(np.radians(angle),axis)
    def place(key, step, pose, explode, station):
        colours = {
            "teal": [0,.440,.474],
            "black": [.006,.006,.006],
            "steel": [.52,.56,.60],
        }
        metal = key in ("washer","bearing","nut","face_bolt","joint_bolt","joining_screw","joining_nut")
        items.append({
            "key": key,
            "step": step,
            "station": station,
            "source": str(stage / (key+".stl")),
            "color": colours["steel" if metal else "black" if key=="rotor" else "teal"],
            "metallic": .86 if metal else 0,
            "pose": pose.tolist(),
            "explode": [float(value) for value in explode],
        })
    place("frame",5,move(),[0,0,0],-1)
    place("rotor",5,move(),[0,0,0],-1)
    half = p["bearing_width"]/2
    hd = p["depth"]/2
    boss = p["boss_height"]
    surface = hd + boss
    # Vertical nut's outside face is one thread pitch above the bolt tip.
    nut_z = surface-p["joint_length"]+p["thread_beyond_nut"]
    for station,angle in enumerate(p["station_angles"]):
        orientation = turn(angle,[0,0,1])
        origin = orientation @ move(x=p["face_radius"], y=p["station_y"])
        radial = orientation[:3,:3] @ np.array([1,0,0])
        for sign,key in ((1,"upper"),(-1,"lower")):
            half_pose = origin @ np.diag([1,1,sign,1])
            lift = np.array([0,0,sign*24])
            place(key,1,half_pose @ move(z=hd),lift,station)
            axle = half_pose @ move(-half,0,hd+p["face_axle_height"]) @ turn(90,[0,1,0])
            place("nut",2,axle @ move(z=p["nut_start"]+half),lift+radial*9,station)
            place("bearing",3,axle,lift-radial*4,station)
            place("washer",3,axle @ move(z=2*half),lift-radial*2,station)
            place("face_bolt",3,axle @ turn(180,[1,0,0]),lift-radial*13,station)
        for x,y in p["mount_points"]:
            place("joining_nut",4,origin @ move(x,y,-surface+p["joining_nut_recess"]-p["joining_nut_height"]),[0,0,-38],station)
            place("joining_screw",7,origin @ move(x,y,surface-p["joining_head_recess"]),[0,0,53],station)
        x,y = p["edge_axle_x"],p["edge_y"]
        place("nut",4,origin @ move(x,y,nut_z),[0,0,-38],station)
        place("joint_bolt",7,origin @ move(x,y,surface),[0,0,53],station)
        edge = origin @ move(p["edge_axle_x"],p["edge_y"],-half)
        place("bearing",6,edge,[0,0,0],station)
        place("washer",6,edge @ move(z=-p["washer_depth"]),[0,0,-8],station)
        place("washer",6,edge @ move(z=half*2),[0,0,8],station)
    return items


def publish(**kwargs):
    folder = kwargs["folder"]
    record = kwargs["record"]
    p = get_parameters(geometry=record["oobb_details"])
    source = (folder/"true.scad").read_text(encoding="utf-8")
    for key, value in p.items():
        if f"{key} = {json.dumps(value,allow_nan=False)};" not in source:
            raise ValueError(f"Rebuild {record['id']} with python working.py before publishing changed {key}")
    if (ROOT/"turret.scad").read_text(encoding="utf-8") not in source:
        raise ValueError("Rebuild the modified turret CAD before publishing the assembly")
    parts = define_inventory(guide_count=len(p["station_angles"]),joint_length=p["joint_length"],
                             joining_length=p["joining_length"],face_length=p["face_bolt_length"],part_id=record["id"])
    output = folder/"assembly"
    raw = output/"render"/"raw"
    raw.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for key, part in parts.items():
            (stage/(key+".scad")).write_text(f"use <{(folder/'true.scad').as_posix()}>;\n$fn=96;\n{part['entry']}\n")
            export_mesh(executable=kwargs["openscad"],staging=stage,name=key)
        items = assembly_instances(parameters=p,stage=stage)
        printed = ("frame","rotor","upper","lower")
        expected = []
        for key in printed:
            mesh = trimesh.load_mesh(stage/(key+".stl"))
            expected.extend([mesh.volume]*parts[key]["quantity"])
        bodies = trimesh.load_mesh(folder/"3dpr.stl").split(only_watertight=False,repair=False)
        actual = [body.volume for body in bodies]
        if len(actual)!=len(expected) or not all(body.is_volume for body in bodies):
            raise ValueError("The print layout must contain one closed mesh for each printed item")
        if not np.allclose(sorted(actual),sorted(expected),atol=.015,rtol=1e-6):
            raise ValueError("Rebuild the print layout before publishing the changed assembly")
        if Counter(item["key"] for item in items) != {k:v["quantity"] for k,v in parts.items()}:
            raise ValueError("Assembly poses disagree with the hardware and printed inventory")
        views = []
        for key in parts:
            views.append({
                "name": "part_"+key,
                "show": [key],
                "single": True,
                "eye": [1,-1,-1] if key=="lower" else [1,-1,1],
            })
        steps = []
        for number, spec in enumerate(record["assembly_steps"],1):
            name = f"step_{number:02d}"
            views.append({
                "name": name,
                "show": list(parts),
                "through": number,
                "spread": [1,1,.8,.65,.55,.35,.18,0][number-1],
                "eye": [1,-.8,-1] if number==4 else [1,-1,1],
            })
            if number<=4:
                views[-1]["station"] = 0
            steps.append({
                **spec,
                "key": name,
                "number": number,
                "loose_parts": dict(Counter(item["key"] for item in items if item["step"]==number)),
            })
        views.append({
            "name": "underside",
            "show": list(parts),
            "eye": [1,-1,-1.4],
        })
        views.append({
            "name": "guide_detail",
            "show": list(parts),
            "station": 0,
            "eye": [-1, -1, 1.2],
            "spread": 0.35,
        })
        for name,spread in (("exploded",1),("book_cover",0)):
            views.append({
                "name": name,
                "show": list(parts),
                "spread": spread,
            })
        job = {
            "output": str(raw),
            "frame_width_mm": p["frame_size"][0],
            "items": items,
            "views": views,
        }
        job_file = stage/"render.json"
        job_file.write_text(json.dumps(job),encoding="utf-8")
        command = [kwargs["blender"],"--background","--factory-startup","--python-exit-code","1",
                   "--python",str(ROOT/"presentation/render_steps.py"),"--",str(job_file)]
        result = subprocess.run(command,capture_output=True,text=True,errors="replace")
        if result.returncode:
            raise RuntimeError(result.stdout[-3500:]+result.stderr[-2000:])
    g = record["oobb_details"]
    title = f'{g["width"]} × {g["height"]} OOBB turret'
    data = {
        "configuration_title": title,
        "style": {
            "page_mm": [297,210],
            "columns": 2,
            "rows": 2,
            "margin_mm": 6,
            "gutter_mm": 4,
            "border": "000000",
            "border_radius_mm": 3,
            "border_width_pt": 3,
            "component_border_width_pt": 1.1,
            "thumbnail_height_mm": 8.5,
            "quantity_shift_mm": 1,
            "font_body_pt": 7,
            "font_code_pt": 6.4,
            "font_url_prefix_pt": 4.8,
            "quantity_pt": 5.8,
        },
        "book": {
            "cover_title": title,
            "cover_subtitle": f'Four 606 guides / Ø{g["turret_diameter"]*15} mm usable centre',
            "project_name": ROOT.name,
            "project_url": PROJECT_URL,
            "logo_svg": "presentation/oomlout-LOGO-unshaded-vector.svg",
            "logo_symbol_subpaths": 3,
            "details_title": "Fitting the guides",
            "details": [
                f'{p["frame_size"][0]:g} mm square frame and Ø{2*p["disc_radius"]:g} mm disc, both {p["depth"]:g} mm thick.',
                "Steps 1–4 show one guide pair. Repeat at all four stations. Quantities cover the complete turret.",
                *[f"{s['number']}. {s['action']}" for s in steps],
                "AI-generated CAD illustrations and instructions. Physical fit has yet to be tested.",
            ],
            "summary_title": "Printed parts",
            "hardware_title": "Purchased hardware",
            "summary_view": "book_cover",
            "signature_pages": 4,
            "summary_step": True,
            "viewer_start": "page-03",
            "viewer_layout": "a4-landscape-four-step",
        },
        "parts": parts,
        "steps": steps,
        "printed_keys": ["frame","rotor","upper","lower"],
        "physical_item_count": len(items),
        "print_layout_sha256": hashlib.sha256((folder/"3dpr.stl").read_bytes()).hexdigest(),
        "cad_sha256": hashlib.sha256((folder/"true.scad").read_bytes()).hexdigest(),
        "logo_source_sha256": hashlib.sha256((ROOT/"presentation/oomlout-LOGO-unshaded-vector.svg").read_bytes()).hexdigest(),
    }
    assembly_booklet.publish(output=output,data=data)
    assembly_booklet.review_outputs(output=output,data=data)
    publish_assets(folder=folder,record=record,data=data)


def publish_assets(**kwargs):
    folder = kwargs["folder"]
    record = kwargs["record"]
    data = kwargs["data"]
    output = folder/"assembly"
    raw = output/"render"/"raw"
    parts = data["parts"]
    assembly_viewer.publish(output=output,data=data)
    with (output/"parts.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,["key","name","id","quantity","identity_source","short_url"],extrasaction="ignore")
        writer.writeheader()
        writer.writerows(parts.values())
    for source,target in (("book_cover","studio"),("exploded","exploded"),("underside","underside"),("guide_detail","guide_detail")):
        with Image.open(raw/(source+".png")) as image:
            sheet = Image.new("RGB",image.size,"#f7f6f1")
            sheet.paste(image,mask=image.getchannel("A"))
            sheet.save(folder/(target+".png"))
    write_part_readme(folder=folder,title=data["configuration_title"],record=record,steps=data["steps"],parts=parts)


def write_readme(**kwargs):
    path = kwargs["path"]
    start = "<!-- oobb-presentation:start -->"
    end = "<!-- oobb-presentation:end -->"
    block = start+"\n"+kwargs["text"].strip()+"\n"+end
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if start in old and end in old:
        before, generated = old.split(start,1)
        _, after = generated.split(end,1)
        block = before+block+after
    path.write_text(block.rstrip()+"\n",encoding="utf-8")


def write_part_readme(**kwargs):
    folder = kwargs["folder"]
    record = kwargs["record"]
    g = record["oobb_details"]
    instructions = "\n\n".join(
        f"**{s['number']}. {s['title']}**\n\n{s['action']}\n\n"
        f"[![{s['title']}](assembly/cards/{s['key']}.png)](assembly/render/raw/{s['key']}.png)"
        for s in kwargs["steps"]
    )
    inventory = []
    for part in kwargs["parts"].values():
        name = part["name"]
        if "identity_source" in part:
            name = f"[{name}]({part['identity_source']})"
        if part["key"]=="washer":
            name += " × 1.5 mm, 6 mm bore"
        inventory.append(f"| {name} | {part['quantity']} |")
    text = f"""# {kwargs['title']}

AI-generated CAD illustrations and instructions. Physical fit is unverified.

## Summary

![Assembled turret](studio.png)

## Details

The 6 mm frame and disc have a {g['turret_diameter']*15} mm usable centre. The disc carries M6 holes on the 15 mm grid and M3 holes on the 7.5 mm half-grid. The outer bearing track stays solid. Exposed frame edges and housing edges have a 1.5 mm radius. Flat lands support the housings. The lower housing captures all three vertical nuts.

![Underside showing the recessed M3 and M6 nuts](underside.png)

## Parts

[Editable P1S project](../../output/{folder.name}_main/working.3mf) · [Plate details](../../output/{folder.name}_main/plates.yaml) · [Complete print layout](3dpr.stl) · [Replacement upper and lower housing pair](guide_pair.stl) · [One-guide fit sample](guide_fit_sample.stl) · [Hardware and quantities](assembly/parts.csv) · [OOMP record](working.yaml)

The frame pocket opens into the disc aperture along two straight sides and has a rounded outer end. The fixed M6 axle locates the edge bearing. Both housings clear its outer race up to the washer seats. Print one replacement housing pair per guide.

| Item | Quantity |
|---|---:|
{chr(10).join(inventory)}

![Exploded production assembly](exploded.png)

## Assembly

[Offline illustrated viewer](assembly/assembly_instructions.html) · [Printable booklet](assembly/assembly_instructions.pdf) · [Clearance model](guide_clearance.scad)

The first four illustrations show one guide. Repeat for all four stations. Two recessed M3 countersunk screws join the housings to the frame. The M6 edge axle passes through both housings and the bearing.

{instructions}
"""
    write_readme(path=folder/"README.md",text=text)


def main(**kwargs):
    selected = kwargs.get("filter","")
    blender = kwargs.get("blender",shutil.which("blender"))
    openscad = kwargs.get("openscad",shutil.which("openscad.com") or shutil.which("openscad"))
    if not blender or not openscad:
        raise FileNotFoundError("Assembly publishing requires Blender and OpenSCAD on PATH")
    for path in catalogue_records(filter=selected):
        print(f"Publishing assembly for {path.parent.name}",flush=True)
        record = yaml.safe_load(path.read_text(encoding="utf-8"))
        publish(folder=path.parent,record=record,blender=blender,openscad=openscad)
    write_catalogue()


def write_catalogue():
    records = sorted(catalogue_records(),key=lambda p:int(p.parent.name.split("_")[3]))
    rows = []
    sizes = []
    for path in records:
        part = yaml.safe_load(path.read_text(encoding="utf-8"))["oobb_details"]
        link = "parts/"+path.parent.name
        sizes.append(f'- [{part["width"]} × {part["height"]}, Ø{part["turret_diameter"]} OOBB centre](../{link}/)')
        rows.append(f'| [{part["width"]} × {part["height"]}]({link}/) | Ø{part["turret_diameter"]*15} mm | [3MF](output/{path.parent.name}_main/working.3mf) · [STL]({link}/3dpr.stl) | [Viewer]({link}/assembly/assembly_instructions.html) · [PDF]({link}/assembly/assembly_instructions.pdf) |')
    example = records[len(records)//2].parent.relative_to(ROOT).as_posix()
    navigation = ROOT/"navigation_oobb"
    navigation.mkdir(exist_ok=True)
    (navigation/"README.md").write_text("# Choose a 6 mm turret\n\n"+"\n".join(sizes)+"\n",encoding="utf-8")
    text = f"""# OOBB turrets

AI-generated CAD illustrations and instructions. Errors possible.

## Summary

Three square frames on the 15 mm OOBB grid carry a rotating 6 mm disc with M6 mounting holes and an M3 half-grid. Four pairs of housings guide the disc on 606 bearings. The editable CAD and generated files are included for printing and modification.

[![Assembled 9 × 9 turret]({example}/studio.png)]({example}/)

## Details

The exposed plate and housing edges have a 1.5 mm radius. Flat housing lands carry the clamping load. Each face roller runs on an M6 × 20 external-hex bolt. Each guide uses one fixed M6 × 40 edge axle and two recessed M3 × 25 countersunk joining screws. Set `bearing_running_clearance_mm` in `get_606_guide` in `working_oomp_populate.py` to adjust both the total face-roller clearance and the radial gap at each edge roller. Washers are M6 × Ø14 × 1.5 mm at the bearing-to-print interfaces.

## Parts

[All turret sizes in Bambu Studio](output/main/working.3mf) · [Plate details](output/main/plates.yaml) · [Browse by plate size](navigation_oobb/) · [Build and publishing instructions](presentation/README.md)

| Frame | Usable centre | Full print | Assembly |
|---|---|---|---|
{chr(10).join(rows)}

## Assembly

Start with the [one-guide fit sample]({example}/guide_fit_sample.stl) to check nut capture, washer seats and the fixed roller clearances. The illustrated books show the full hardware inventory and sequence. Physical fit has yet to be tested.

Run `python working.py` to populate the records and rebuild the drawings, print models, renders and assembly books. Run `python working.py --assembly-only` to republish from the current CAD. Run `python -m unittest discover -s tests` for the fit and mesh checks.
"""
    write_readme(path=ROOT/"README.md",text=text)


if __name__ == "__main__":
    main()
