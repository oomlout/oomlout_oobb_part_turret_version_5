"""Build the project overview and exact per-design reproduction notes."""
import argparse
import ast
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "showcase"
START = "<!-- workshop:start -->"
END = "<!-- workshop:end -->"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def template(name, **kwargs):
    return read(KIT / (name + ".md")).strip().format(**kwargs)


def refresh(path, body, check, title=None, remove=None):
    old = read(path) if path.is_file() else ""
    if old.count(START) != old.count(END) or old.count(START) > 1:
        raise ValueError(f"Malformed workshop section in {path}")
    block = START + "\n" + body.strip() + "\n" + END
    if START in old:
        a, tail = old.split(START)
        new = a + block + tail.split(END, 1)[1]
    else:
        text = old or f"# {title}\n"
        if remove:
            text = "\n".join(s for s in text.split("\n") if remove not in s or "![" not in s)
        heading = re.search(r"^# .+$", text, flags=re.M)
        if not heading:
            text = f"# {title}\n\n" + text
            heading = re.search(r"^# .+$", text, flags=re.M)
        new = text[:heading.end()] + "\n\n" + block + "\n\n" + text[heading.end():].lstrip("\n")
        new = new.rstrip() + "\n"
    if old != new:
        if check:
            raise ValueError(f"Refresh {path}")
        newline = "\r\n" if path.exists() and b"\r\n" in path.read_bytes() else "\n"
        path.write_text(new, encoding="utf-8", newline=newline)


def parameters(data):
    result = {}
    def walk(d, prefix=""):
        for key, val in d.items():
            if not isinstance(key, str) or key.startswith("taxonomy") or key in (
                    "id","order","oobb_type","run_scad","run_solidcraft","printed_pieces",
                    "url","title","display_name","name","file","sha256","quantity","catalogue_plate",
                    "unit","units","evidence","open_checks","build_note","reference","image"):
                continue
            if isinstance(val, dict) and prefix.count(".") < 2:
                walk(val, prefix + key + ".")
            elif isinstance(val, (int, float, str, bool, list)) and len(str(val)) < 145:
                if not isinstance(val, list) or all(isinstance(v, (int,float,str)) for v in val):
                    result[prefix+key] = val
    walk(data)
    return dict(list(result.items())[:14])


def fact_table(data, values):
    rows = ["Input | Value", "---|---"]
    for k,v in values.items():
        unit = (data.get("units") or {}).get(k, "") if isinstance(data.get("units"),dict) else ""
        rows.append(f"`{k}` | `{v}` {unit}".rstrip().replace("\n"," "))
    return "\n".join(rows) if len(rows)>2 else ""


def example(folder, brief, data, record, pieces):
    ident = folder.name
    lines = ["from pathlib import Path", "import subprocess", "import shutil",
             f'part = Path("parts") / "{ident}"', 'output = Path("build") / "recreate" / part.name',
             "output.mkdir(parents=True, exist_ok=True)"]
    run = "Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters."
    mode = brief["mode"]
    if mode == "cutout":
        args = ", ".join(f"{k}={record[k]!r}" for k in ("depth","diameter_cutout","multiple","buffer"))
        lines += ["from working_populate import get_plate_cutout_option", f"option = get_plate_cutout_option({args})"]
    if mode=="gearbox":
        lines += ["import sys", 'design = part / "gearbox_controls.solidcraft"',
                  'subprocess.run([sys.executable, "action_export_native.py", "--design", str(design),',
                  '                "--output", str(output / "native")], check=True)']
        run = "From the repository root use Python and the configured SolidCraft helper. The SCAD wrappers import existing STL files. Recreate the model from its native design."
    elif mode=="boards" and not (folder/"3dpr.scad").is_file():
        run = "This record has no verified printable layout. Inspect the board evidence before creating geometry. Run this from the root with Python and PyYAML."
        lines += ["import yaml", 'board = yaml.safe_load((part / "working.yaml").read_bytes())',
                  f'assert board["board_id"] == {data["board_id"]!r}',
                  'print(board.get("board_size_mm"), board.get("mounting_hole_status"), board.get("mounting_evidence"))']
    elif mode=="shelves" and "marking_guide" in ident:
        run = "Run in the project Python environment with trimesh and manifold3d installed."
        lines += ["from working_guide import specification, mesh_for",
                  f'spec = specification(stock_mm={data["select"]["stock_mm"]!r})',
                  'mesh_for(spec=spec, printable=True).export(output / "3dpr.stl")']
    else:
        sources = []
        if (folder/"3dpr.scad").is_file() or mode=="cutout":
            sources.append("3dpr.scad")
        elif (folder/"assembly.scad").is_file():
            sources.append("assembly.scad")
            run += " This is an assembled view. Use the separate cutting and bracket files for fabrication."
        sources.extend(p.name+"/3dpr.scad" for p in pieces if (p/"3dpr.scad").is_file() or mode=="cutout")
        if not sources:
            raise ValueError(f"No geometry for {ident}")
        lines += ['cad = shutil.which("openscad")', 'if not cad:', '    raise FileNotFoundError("OpenSCAD")']
        if len(sources) <= 5:
            lines.append(f"files = {sources!r}")
        else:
            lines += ["files = [", *[f"    {s!r}," for s in sources], "]"]
        lines += ['for name in files:', '    dst = output / Path(name).with_suffix(".stl")',
                  '    dst.parent.mkdir(parents=True, exist_ok=True)',
                  '    subprocess.run([cad, "-o", str(dst), str(part / name)], check=True)',
                  '    assert dst.stat().st_size > 84, dst']
    if "OpenSCAD" in run:
        lines[3:3] = [""]
    code = "\n".join(lines)
    ast.parse(code)
    return run, code


def guide(folder, brief, check, top=False):
    ident = folder.name
    base = "parts/"+ident+"/" if top else ""
    rel = "" if top else "../../"
    mode = brief["mode"]
    definition = ROOT/"config/part_details"/ident/"working.yaml"
    record = {}
    if mode in ("cutout","boards") or not definition.is_file():
        record = yaml.safe_load((folder/"working.yaml").read_bytes())
    if mode == "cutout":
        data = {k:record[k] for k in ("depth","diameter_cutout","multiple","buffer","radius_cutout","width","height")}
        source = "working_populate.py"
    else:
        data = yaml.safe_load(definition.read_bytes()) if definition.exists() else record
        source = definition.relative_to(ROOT).as_posix() if definition.exists() else "working_oomp_populate.py"
    values = parameters(data)
    if mode=="boards":
        for k in ("board_size_mm","mounting_hole_status","mounting_geometry_ready"):
            if k in record:
                values[k]=record[k]
    pieces = sorted((p for p in folder.iterdir() if re.fullmatch("part_[0-9]+",p.name) and p.is_dir()),
                    key=lambda p:int(p.name[5:]))
    run, code = example(folder,brief,data,record,pieces)
    links = [f"[Design]({base}README.md)",f"[Edit inputs]({rel}{source})",
             f"[Resolved record]({base}working.yaml)"]
    if (ROOT/"parts_source"/ident/"working.yaml").is_file():
        links.append(f"[Populated record]({rel}parts_source/{ident}/working.yaml)")
    if top:
        links.insert(1, f"[Part notes]({base}README_AI.md)")
    else:
        links.append("[Project workflow](../../README_AI.md)")
    outputs = []
    for name, label in (("3dpr.scad","Layout SCAD"),("3dpr.stl","Layout STL"),
                        ("3dpr_solidcraft.stl","Native print mesh"),("working.3mf","Printer project"),
                        ("plates.yaml","Plate assignments"),("checks.json","Fit checks"),
                        ("cutting.pdf","Cut sheet"),("assembly/assembly_instructions.pdf","Assembly PDF")):
        if (folder/name).is_file() or (mode=="cutout" and name in ("3dpr.scad","3dpr.stl")):
            outputs.append(f"[{label}]({base}{name})")
    if pieces:
        outputs.append(f"[First of {len(pieces)} indexed pieces]({base}part_1/)")
    notes = data.get("build_note") or data.get("fabrication",{}).get("open_checks") if isinstance(data.get("fabrication",{}),dict) else ""
    if not isinstance(notes,str):
        notes = ""
    action = brief["source"].replace("{id}",ident).replace("{root}",rel)
    facts = fact_table(data,values)
    body = template("recreate", label="Recreate the featured design" if top else "Recreate this design",
                    paths=" · ".join(links),facts=f"Full ID `{ident}`\n\n"+facts,
                    instruction=run,code=code,source_run=action,
                    check=(brief["verify"]+" "+notes).strip(),outputs=" · ".join(outputs))
    if not top:
        refresh(folder/"README_AI.md",body,check,ident+" · reproduction")
        refresh(folder/"README.md","[Recreate this exact design](README_AI.md) · [Project overview](../../"+brief["home"]+")",check,ident)
    return body


def main(**kwargs):
    kwargs.setdefault("render",False)
    kwargs.setdefault("check",False)
    brief = json.loads(read(KIT/"brief.json"))
    check = kwargs["check"]
    if kwargs["render"]:
        if (KIT/"prepare.py").exists():
            subprocess.run([sys.executable,"-B","showcase/prepare.py"],cwd=ROOT,check=True)
        subprocess.run(brief["render"],cwd=ROOT,check=True)
    for key in ("image","scene"):
        if not (ROOT/brief[key]).is_file():
            raise FileNotFoundError(brief[key])
    folder = ROOT/"parts"/brief["id"]
    folders = ROOT/("parts_source" if brief["mode"]=="cutout" else "config/part_details")
    ids = {p.parent.name for p in folders.glob("*/working.yaml")} - set(brief.get("exclude",[]))
    ids.update(brief.get("extra",[]))
    if folder.name not in ids:
        raise ValueError(folder)
    for ident in sorted(ids):
        guide(ROOT/"parts"/ident,brief,check)
    links = []
    for name,label in brief["links"]:
        if not (ROOT/name).exists():
            raise FileNotFoundError(name)
        links.append(f"[{label}]({name})")
    home = template("overview",purpose=brief["purpose"],links=" · ".join(links),
                    photo=brief["photo"]+"\n\n" if brief["photo"] else "",
                    alt=brief["example"],image=brief["image"],scene=brief["scene"],
                    caption=brief["caption"],check=brief["check"],credit=brief["credit"])
    refresh(ROOT/brief["home"],home,check,brief["example"],brief.get("photo_path"))
    root = guide(folder,brief,check,top=True)
    root += "\n\n## Rebuild the documentation\n\n"+brief["edit"]
    root += (" Each design has its own `parts/<full-id>/README_AI.md`. "
             "Run `python working_showcase.py` to refresh the workshop sections and "
             "`python working_showcase.py --check` to detect drift. "
             "Run `python working_showcase.py --render` to rebuild the [Blender scene]("+brief["scene"]+").")
    refresh(ROOT/"README_AI.md",root,check,brief["example"]+" · reproduction")
    print(f"Checked {len(ids)} designs" if check else f"Published notes for {len(ids)} designs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--render",action="store_true")
    flags.add_argument("--check",action="store_true")
    main(**vars(parser.parse_args()))
