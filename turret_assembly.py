"""Generate the per-size OOBB assembly books, viewer, inventory and catalogue."""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import trimesh
import yaml
from PIL import Image
from trimesh.transformations import rotation_matrix, translation_matrix

from presentation import assembly_booklet, assembly_viewer
from turret_cad import export_mesh, get_parameters
from working_oomp_populate import catalogue_records, get_active_parts, build_oomp_id
import working_pieces


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "components/print_profiles"))
from print_project_readmes import render_part_print_summary


PROJECT_URL = "https://github.com/oomlout/oomlout_oobb_part_turret_version_5"
VIEWER_ROOT = "https://oomlout.github.io/oomlout_oobb_part_turret_version_5/parts"


def viewer_url(folder):
    return f"{VIEWER_ROOT}/{folder.name}/assembly/assembly_instructions.html"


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


def file_hash(path):
    content = path.read_bytes()
    if path.suffix in (".py", ".scad", ".yaml", ".svg", ".html", ".json"):
        content = content.replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()


def render_inputs(folder, job, parts):
    scene = dict(job)
    scene.pop("output")
    scene["items"] = []
    for item in job["items"]:
        scene["items"].append(dict(item, source=Path(item["source"]).name))
    scene["entries"] = {key: part["entry"] for key, part in parts.items()}
    scene["cad"] = file_hash(folder / "true.scad")
    scene["stl"] = file_hash(folder / "3dpr.stl")
    scene["renderer"] = file_hash(ROOT / "presentation/render_steps.py")
    return hashlib.sha256(json.dumps(scene, sort_keys=True).encode()).hexdigest()


def publish(**kwargs):
    reuse = kwargs.get("reuse_renders", False)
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
        items = assembly_instances(parameters=p,stage=stage)
        if not reuse:
            for key, part in parts.items():
                (stage/(key+".scad")).write_text(f"use <{(folder/'true.scad').as_posix()}>;\n$fn=96;\n{part['entry']}\n")
                export_mesh(executable=kwargs["openscad"],staging=stage,name=key)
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
        signature = render_inputs(folder, job, parts)
        images = [raw / (view["name"] + ".png") for view in views]
        if reuse:
            previous = json.loads((output / "assembly_manifest.json").read_bytes())
            if previous["render_inputs"] != signature or previous["illustrations"] != {
                    path.name: file_hash(path) for path in images}:
                raise ValueError(f"Scene changed for {folder.name}. Run the full build.")
        else:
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
            "viewer_layout": "a4-landscape-four-step",
        },
        "parts": parts,
        "steps": steps,
        "printed_keys": ["frame","rotor","upper","lower"],
        "physical_item_count": len(items),
        "print_layout_sha256": hashlib.sha256((folder/"3dpr.stl").read_bytes()).hexdigest(),
        "cad_sha256": file_hash(folder / "true.scad"),
        "render_inputs": signature,
        "illustrations": {path.name: file_hash(path) for path in images},
        "logo_source_sha256": file_hash(ROOT / "presentation/oomlout-LOGO-unshaded-vector.svg"),
    }
    sources = [
        "working_populate.py", "working_oomp_populate.py", "working_oomp.py",
        "working_3mf.py", "working_pieces.py", "working_printed_pieces.py",
        "turret.scad", "turret_assembly.py", "turret_cad.py",
        "presentation/assembly_booklet.py", "presentation/assembly_book_sheets.py",
        "presentation/assembly_viewer.py", "presentation/scripts/assembly_offline.py",
        "presentation/templates/assembly_page_viewer.html",
        f"config/part_details/{folder.name}/working.yaml",
        f"parts/{folder.name}/working.yaml", f"parts/{folder.name}/pieces.json",
        f"parts/{folder.name}/true.scad", f"parts/{folder.name}/3dpr.stl",
    ]
    data["source_hashes"] = {name: file_hash(ROOT / name) for name in sources}
    working_pieces.index_book(folder=folder, data=data)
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
    with (output/"parts.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,["key","name","id","quantity","identity_source","short_url"],extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        for item in parts.values():
            writer.writerows(item.get("pieces", [item]))
    assembly_viewer.publish(output=output,data=data)
    for source,target in (("book_cover","studio"),("exploded","exploded"),("underside","underside"),("guide_detail","guide_detail")):
        with Image.open(raw/(source+".png")) as image:
            sheet = Image.new("RGB",image.size,"#f7f6f1")
            sheet.paste(image,mask=image.getchannel("A"))
            sheet.save(folder/(target+".png"))
            if target == "studio":
                sheet.thumbnail((480, 480), Image.Resampling.LANCZOS)
                sheet.save(folder / "studio_thumbnail.png")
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


def guide_links(folder):
    path = folder.relative_to(ROOT).as_posix()
    html = f"{PROJECT_URL}/raw/refs/heads/main/{path}/assembly/assembly_instructions.html"
    pdf = f"{PROJECT_URL}/blob/main/{path}/assembly/assembly_instructions.pdf"
    return (f"[Open assembly viewer]({viewer_url(folder)}) · "
            f"[Offline assembly guide (HTML)]({html}) · [Full assembly guide (PDF)]({pdf}?raw=true)")


def piece_links(items):
    return " · ".join(f'[P{piece["index"]}](part_{piece["index"]}/)' for piece in items)


def introduced(step):
    rows = []
    for key, copies in step.get("pieces", {}).items():
        rows.append(piece_links(copies))
    return (" · ".join(rows) + "\n\n") if rows else ""


def write_part_readme(**kwargs):
    folder = kwargs["folder"]
    record = kwargs["record"]
    g = record["oobb_details"]
    print_summary = render_part_print_summary(folder, folder, ROOT)
    instructions = "\n\n".join(
        f"**{s['number']}. {s['title']}**\n\n{s['action']}\n\n"
        f"{introduced(s)}[![{s['title']}](assembly/cards/{s['key']}.png)](assembly/render/raw/{s['key']}.png)"
        for s in kwargs["steps"]
    )
    inventory = []
    for part in kwargs["parts"].values():
        name = part["name"]
        if part.get("pieces"):
            name += " · " + piece_links(part["pieces"])
        if "identity_source" in part:
            name = f"[{name}]({part['identity_source']})"
        if part["key"]=="washer":
            name += " × 1.5 mm, 6 mm bore"
        inventory.append(f"| {name} | {part['quantity']} |")
    text = f"""# {kwargs['title']}

{guide_links(folder)}

AI-generated CAD illustrations and instructions. Physical fit is unverified.

## Summary

![Assembled turret](studio.png)

## Details

The {g["depth"]} mm frame and disc have a {g['turret_diameter']*15} mm usable centre. The disc carries M6 holes on the 15 mm grid and M3 holes on the 7.5 mm half-grid. The outer bearing track stays solid. Exposed frame edges and housing edges have a 1.5 mm radius. Flat lands support the housings. The lower housing captures all three vertical nuts.

![Underside showing the recessed M3 and M6 nuts](underside.png)

## Parts

[Complete print layout](3dpr.stl) · [Replacement housing pair](guide_pair.stl) · [One-guide fit sample](guide_fit_sample.stl) · [Parts and hardware CSV](assembly/parts.csv)

The frame pocket opens into the disc aperture along two straight sides and has a rounded outer end. The fixed M6 axle locates the edge bearing. Both housings clear its outer race up to the washer seats. Print one replacement housing pair per guide.

| Item | Quantity |
|---|---:|
{chr(10).join(inventory)}

### Sort the fasteners

| Position | Per guide | Complete turret |
| --- | --- | --- |
| Face rollers | 2 bearings, 2 washers, 2 M6 × 20 bolts, 2 M6 nuts | 8 bearings and 8 washers |
| Edge roller | 1 bearing, 2 washers, 1 M6 × 40 bolt, 1 M6 nut | 4 bearings and 8 washers |
| Frame joint | 2 M3 × 25 countersunk screws and 2 M3 nuts | 8 screws and 8 nuts |

A washer separates each printed surface from a bearing. Use the small fit sample to check one guide before committing to the complete plate. The sample and replacement pair are optional.

![Exploded production assembly](exploded.png)

{print_summary}

## Assembly

[Open assembly viewer]({viewer_url(folder)}) · [Printable booklet](assembly/assembly_instructions.pdf) · [Clearance model](guide_clearance.scad)

The first four illustrations show one guide. Repeat for all four stations. Two recessed M3 countersunk screws join the housings to the frame. The M6 edge axle passes through both housings and the bearing.

{instructions}
"""
    write_readme(path=folder/"README.md",text=text)
    clearance = g["guide"]["bearing_running_clearance_mm"]
    write_readme(path=folder/"README_AI.md", text=f"""# {kwargs['title']} build notes

[Editable definition](../../config/part_details/{folder.name}/working.yaml) · [Resolved geometry](working.yaml) · [Print identities](pieces.json) · [Guide sources](assembly/assembly_manifest.json)

This design uses a {g['width']} × {g['height']} grid and a {g['depth']} mm frame and disc. The usable centre is Ø{g['turret_diameter'] * 15} mm. The disc itself is Ø{2*g['housing']['disc_radius_mm']:g} mm. The running clearance is {clearance:g} mm across the face rollers and {clearance:g} mm at each edge roller.

Keep P1 for the frame, P2 for the disc, P3–P6 for upper housings and P7–P10 for lower housings. The lower pieces have three underside nut seats. Each of four guide pairs uses two face rollers and one edge roller. Verify the hardware against [the parts list](assembly/parts.csv).

Run `python action_make_all.py --filter {g['width']}_width --slice` from the repository root to rebuild this size. Rebuild without the filter to refresh the [combined print project](../../output/main/README.md). See [build notes](../../README_AI.md).
""")


def refresh_print_readmes(**kwargs):
    for record_path in catalogue_records(filter=kwargs.get("filter", "")):
        folder = record_path.parent
        manifest = folder / "assembly/assembly_manifest.json"
        if manifest.is_file():
            data = json.loads(manifest.read_bytes())
            record = yaml.safe_load(record_path.read_bytes())
            write_part_readme(folder=folder, title=data["configuration_title"], record=record,
                              steps=data["steps"], parts=data["parts"])
    write_catalogue()


def main(**kwargs):
    selected = kwargs.get("filter","")
    blender = kwargs.get("blender",shutil.which("blender"))
    openscad = kwargs.get("openscad",shutil.which("openscad.com") or shutil.which("openscad"))
    reuse = kwargs.get("reuse_renders", False)
    if not reuse and (not blender or not openscad):
        raise FileNotFoundError("Assembly publishing requires Blender and OpenSCAD on PATH")
    designs = {build_oomp_id(part): part for part in get_active_parts() if selected in build_oomp_id(part)}
    paths = list(catalogue_records(filter=selected))
    if not paths or len(paths) != len(designs):
        raise ValueError("Missing turret records or filter has no matches")
    for path in paths:
        print(f"Publishing assembly for {path.parent.name}",flush=True)
        record = yaml.safe_load(path.read_text(encoding="utf-8"))
        expected = designs[path.parent.name]
        if any(record.get(key) != val for key, val in expected.items()):
            raise ValueError(f"Repopulate {path.parent.name} before publishing")
        publish(folder=path.parent,record=record,blender=blender,openscad=openscad,reuse_renders=reuse)
    write_catalogue()


def publish_navigation(records):
    navigation = ROOT/"navigation_oobb"
    navigation.mkdir(exist_ok=True)
    sizes = []
    taxonomy = ("width", "height", "depth", "turret_diameter", "bearing", "number_of_guides")
    for folder, part in records:
        leaf = navigation.joinpath(*(f"{part[key]}_{key}" for key in taxonomy))
        title = f'{part["width"]} × {part["height"]} turret, Ø{part["turret_diameter"] * 15} mm usable centre'
        leaf.mkdir(parents=True, exist_ok=True)
        source = folder / "3dpr.stl"
        target = leaf / source.name
        shutil.copyfile(source, target)
        if source.read_bytes() != target.read_bytes():
            raise ValueError(f"Navigation mesh differs from the production STL for {folder.name}")
        link = Path(os.path.relpath(folder, leaf)).as_posix()
        (leaf / "oomp_id.txt").write_text(f"{folder.name}\n", encoding="utf-8")
        (leaf / "README.md").write_text(
            f"# {title}\n\n[Part and assembly guide]({link}/) · [Print layout STL](3dpr.stl)\n\n"
            f"OOMP ID `{folder.name}`\n", encoding="utf-8")
        sizes.append(f"- [{title}]({leaf.relative_to(navigation).as_posix()}/)")
    (navigation/"README.md").write_text("# Choose a 6 mm turret\n\n"+"\n".join(sizes)+"\n",encoding="utf-8")


def write_catalogue():
    records = [(path.parent, yaml.safe_load(path.read_bytes())["oobb_details"]) for path in catalogue_records()]
    if not records:
        return
    records.sort(key=lambda record: (record[1]["width"], record[1]["height"]))
    publish_navigation(records)
    if not all((folder / "assembly/assembly_instructions.pdf").is_file() for folder, _ in records):
        return
    rows = []
    guides = []
    for folder, part in records:
        size = f'{part["width"]} × {part["height"]}'
        link = folder.relative_to(ROOT).as_posix()
        guides.append(f"**{size}** · {guide_links(folder)}")
        thumbnail = "studio_thumbnail.png" if (folder / "studio_thumbnail.png").is_file() else "studio.png"
        rows.append(
            f'| [![{size} turret]({link}/{thumbnail})]({link}/) | [{size} turret]({link}/) · '
            f'Ø{part["turret_diameter"] * 15} mm usable centre | '
            f'[Open viewer]({viewer_url(folder)}) | [PDF]({link}/assembly/assembly_instructions.pdf) |'
        )
    example = records[len(records)//2][0].relative_to(ROOT).as_posix()
    print_links = ""
    if (ROOT / "output/main/README.md").is_file():
        print_links = """## 3D Print

Choose a plate from the [print summary](output/main/README.md) or browse the [combined Bambu Studio files](output/main/). Each design's editable 3MF and plate notes are under **Parts** in its README.

"""
    text = f"""# OOBB turrets

These 3D-printable rotary mounts use square frames on [Oomlout’s 15 mm OOBB grid](https://github.com/oomlout/oomlout_oobb_version_5). Each 6 mm disc turns on four 606-bearing guides and carries M6 holes on the grid and M3 holes on the half-grid.

This is an entirely AI-generated coding project. The source code is largely unreadable by humans, but usable generated files are included. It is published so others can use their own AI tools to understand, modify and regenerate the design.

AI-generated CAD illustrations and instructions. Errors possible. Physical fit has yet to be tested.

{(chr(10)*2).join(guides)}

[![Assembled 9 × 9 turret]({example}/studio.png)]({example}/)

## Details

The exposed plate and housing edges have a 1.5 mm radius. Flat housing lands carry the clamping load. Each face roller runs on an M6 × 20 external-hex bolt. Each guide uses one fixed M6 × 40 edge axle and two recessed M3 × 25 countersunk joining screws. Set `bearing_running_clearance_mm` in the [size definition](config/part_details/) to adjust both the total face-roller clearance and the radial gap at each edge roller. Washers are M6 × Ø14 × 1.5 mm at the bearing-to-print interfaces.

[Browse by size](navigation_oobb/) · [Build and publishing instructions](presentation/README.md)

{print_links}## Assembly

Choose a frame size for its assembly guide, hardware list and fit sample.

| Turret | Design | Assembly viewer | Booklet |
| --- | --- | --- | --- |
{chr(10).join(rows)}
"""
    write_readme(path=ROOT/"README.md",text=text)
    write_readme(path=ROOT/"README_AI.md", text="""# Rebuild the 606-bearing turrets

Edit the [per-size definitions](config/part_details/) and keep the full taxonomy ID as the directory name. The [populate stage](working_populate.py) checks the numbered copies. [The common guide recipe](working_oomp_populate.py) defines the bearing cutout once for all sizes. [Materialization](working_oomp.py) resolves each parent identity.

Run `python action_make_all.py --slice` for CAD, drawings, individual prints, 3MFs, assembly books and the catalogue. The [print stage](working_3mf.py) matches each physical body to the definition. Never change a published piece number to match a new plate ordering. All four guides share the same 606 profile.

Use `python action_generate_readmes.py` to republish books with the existing illustrations. The publisher compares the scene, renderer, CAD, production layout and illustration hashes before reuse. Use the full build for geometry changes. Run `python -m unittest discover -s tests` and `python action_check_viewers.py` before publishing.

[Build instructions](presentation/README.md) · [Assembly and print files](README.md) · [Combined plates](output/main/README.md)
""")


if __name__ == "__main__":
    main()
