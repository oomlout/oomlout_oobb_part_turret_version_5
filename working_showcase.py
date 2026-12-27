"""Generate README and agent sections from working_ai.yaml and the design records."""
import argparse
import ast
from functools import lru_cache
import json
import posixpath
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote, unquote

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "showcase"
START = "<!-- workshop:start -->"
END = "<!-- workshop:end -->"
ENV = Environment(loader=FileSystemLoader(KIT / "templates"), undefined=StrictUndefined,
                  autoescape=False, auto_reload=False)


def read(path):
    return path.read_text(encoding="utf-8-sig")


def template(name, **kwargs):
    return ENV.get_template(name + ".md.j2").render(**kwargs).strip()


@lru_cache(maxsize=1)
def sparse_files():
    """Include tracked assets deliberately omitted by a sparse checkout."""
    if not (ROOT / ".git").exists():
        return set()
    git = ["git", "-C", str(ROOT)]
    setting = subprocess.run([*git, "config", "--bool", "core.sparseCheckout"],
                             capture_output=True, text=True)
    if setting.stdout.strip() != "true":
        return set()
    files = subprocess.check_output([*git, "ls-files", "-t", "-z"])
    return {s[2:].decode("utf8") for s in files.split(b"\0") if s.startswith(b"S ")}


def available(path):
    return path.relative_to(ROOT).as_posix() in sparse_files() or path.is_file()


def resolve_links(entries, ident, folder=ROOT, prefix=""):
    links = []
    for entry in entries:
        label = entry["label"]
        if ("path" in entry) == ("url" in entry):
            raise ValueError(f"Choose a path or URL for {label}")
        if "url" in entry:
            url = entry["url"]
            if not url.startswith("https://"):
                raise ValueError(url)
        else:
            if "{id}" in entry["path"] and not ident:
                continue
            name = entry["path"].replace("{id}", ident or "")
            if Path(name).anchor or ".." in Path(name).parts:
                raise ValueError(name)
            path = folder / name
            if not available(path) and not path.is_dir():
                if entry.get("optional", False):
                    continue
                raise FileNotFoundError(path)
            url = prefix + quote(name, safe="/.-_")
        links.append((label, url))
    return links


def plate_dimensions(data):
    fab = data.get("fabrication")
    if not isinstance(fab, dict) or fab.get("form") not in ("plate", "strip", "disc"):
        return None
    if not {"grid_mm", "edge_allowance_mm"} <= fab.keys():
        return None
    pitch, trim = fab["grid_mm"], fab["edge_allowance_mm"]
    w, h = data["width"], data["height"]
    return dict(form=fab["form"], pitch=pitch, depth=data["depth"],
                width=w*pitch-trim, height=h*pitch-trim,
                span_w=(w-1)*pitch, span_h=(h-1)*pitch)


def fact_rows(data, values):
    rows = []
    for key, value in values.items():
        unit = data.get("units", {}).get(key, "") if isinstance(data.get("units"), dict) else ""
        if key.startswith("hinge."):
            unit = "degrees" if key in ("hinge.initial_angle", "hinge.layout.limit") else "mm"
        text = str(value).replace("\n", " ").replace("|", r"\|")
        rows.append((key, text, unit))
    return rows



def guide_links(text, page, project):
    """Turn links to assembly HTML into links to the project's published viewers."""
    site = project.get("guide_site")
    if not site:
        return text
    if not site.startswith("https://"):
        raise ValueError("Use HTTPS for guide_site")
    routes = project.get("guide_routes", {})
    parent = page.parent.relative_to(ROOT).as_posix()

    def viewer(match):
        label, href = match.groups()
        if "://" in href or href.startswith("#"):
            return match.group()
        filename, _, anchor = href.partition("#")
        key = posixpath.normpath(posixpath.join(parent, unquote(filename)))
        if key.startswith("../") or not available(ROOT / key):
            return match.group()
        route = routes.get(key, key)
        dest = site.rstrip("/") + "/" + quote(route, safe="/._-")
        if anchor:
            dest += "#" + anchor
        if label in ("Offline guide", "Offline viewer", "Offline assembly guide (HTML)", "Offline page viewer"):
            label = "Open assembly guide"
        return f"[{label}]({dest})"

    return re.sub(r"\[([^\]\n]+)\]\(([^)\s]*assembly_instructions\.html(?:#[^)\s]*)?)\)", viewer, text)


def refresh(path, body, check, title=None, remove=None, heading_text=None, project=None):
    old = read(path) if path.is_file() else ""
    if old.count(START) != old.count(END) or old.count(START) > 1 or old.find(END) < old.find(START):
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
    if heading_text:
        new = re.sub(r"^# .+$", lambda _: "# " + heading_text, new, count=1, flags=re.M)
    if project:
        new = guide_links(new, path, project)
    if old != new:
        if check:
            raise ValueError(f"Refresh {path}")
        newline = "\r\n" if path.exists() and b"\r\n" in path.read_bytes() else "\n"
        path.write_text(new, encoding="utf-8", newline=newline)


def parameters(data):
    # Lead with the loaded linkage dimensions. The separate credit block owns attribution.
    if "hinge" in data:
        hinge = data["hinge"]
        fields = {k: data[k] for k in ("width", "height", "depth") if k in data}
        fields["hinge.initial_angle"] = hinge["initial_angle"]
        if "defaults" in hinge:
            fields.update({f"hinge.defaults.{k}": v for k, v in hinge["defaults"].items()})
        elif "layout" in hinge:
            for k in ("pitch", "faceGap", "slideWidth", "limit", "A", "B", "F", "G", "doorDepth", "reveal"):
                fields[f"hinge.layout.{k}"] = hinge["layout"][k]
        return fields
    result = {}
    def walk(d, prefix=""):
        for key, val in d.items():
            if not isinstance(key, str) or key.startswith("taxonomy") or key in (
                    "id","order","oobb_type","run_scad","run_solidcraft","printed_pieces",
                    "url","title","display_name","name","file","sha256","quantity","catalogue_plate",
                    "unit","units","credit","evidence","open_checks","build_note","reference","image"):
                continue
            if isinstance(val, dict) and prefix.count(".") < 2:
                walk(val, prefix + key + ".")
            elif isinstance(val, (int, float, str, bool, list)) and len(str(val)) < 145:
                if not isinstance(val, list) or all(isinstance(v, (int,float,str)) for v in val):
                    result[prefix+key] = val
    walk(data)
    return dict(list(result.items())[:14])


def example(folder, brief, data, record, pieces, instructions):
    ident = folder.name
    lines = ["from pathlib import Path", "import subprocess", "import shutil",
             f'part = Path("parts") / "{ident}"', 'output = Path("build") / "recreate" / part.name',
             "output.mkdir(parents=True, exist_ok=True)"]
    run = instructions["scad"]
    mode = brief["mode"]
    if data.get("oobb_type") == "shelf_unit":
        unit = data["select"]["unit"]
        lines += ["import yaml", "from working_oomp_populate import parse_units",
                  f'config = Path("{data["unit_source"]}")',
                  f'unit = next(u for u in parse_units(config.read_text(encoding="utf-8-sig")) if u["id"] == {unit!r})']
        if record.get("plywood"):
            lines += ["import working_plywood", "from working_brackets import EDGE_RADIUS",
                      'stock = yaml.safe_load(Path("config/brackets/stock.yaml").read_bytes())',
                      'plan = working_plywood.design(unit=unit, edge_radius_mm=stock.get("edge_radius_mm", EDGE_RADIUS))']
        else:
            lines += ["import working_panels", "plan = working_panels.design(unit=unit)"]
        lines += ['print([panel["code"] for panel in plan["panels"]])']
        run = instructions["shelf"]
    if mode == "cutout":
        args = ", ".join(f"{k}={record[k]!r}" for k in ("depth","diameter_cutout","multiple","buffer"))
        lines += ["from working_populate import get_plate_cutout_option", f"option = get_plate_cutout_option({args})"]
    if mode=="gearbox":
        lines += ["import sys", "from uuid import uuid4", 'design = part / "gearbox_controls.solidcraft"',
                  'subprocess.run([sys.executable, "action_export_native.py", "--design", str(design),',
                  '                "--output", str(output / uuid4().hex)], check=True)']
        run = instructions["gearbox"]
    elif mode == "starter" and not (folder/"3dpr.scad").is_file():
        run = instructions["record"]
        lines += ["import yaml",
                  'source = Path("config/part_details") / part.name / "working.yaml"',
                  'data = yaml.safe_load(source.read_bytes())',
                  'print(data)']
    elif mode=="boards" and not (folder/"3dpr.scad").is_file():
        run = instructions["evidence"]
        lines += ["import yaml", 'board = yaml.safe_load((part / "working.yaml").read_bytes())',
                  f'assert board["board_id"] == {data["board_id"]!r}',
                  'print(board.get("board_size_mm"), board.get("mounting_hole_status"), board.get("mounting_evidence"))']
    elif mode=="shelves" and "marking_guide" in ident:
        run = instructions["marking"]
        lines += ["from working_guide import specification, mesh_for",
                  f'spec = specification(stock_mm={data["select"]["stock_mm"]!r})',
                  'mesh_for(spec=spec, printable=True).export(output / "3dpr.stl")']
    else:
        sources = []
        if available(folder/"3dpr.scad"):
            sources.append("3dpr.scad")
        elif (folder/"assembly.scad").is_file():
            sources.append("assembly.scad")
            run += " " + instructions["assembly"]
        sources.extend(p.name+"/3dpr.scad" for p in pieces if available(p/"3dpr.scad"))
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


def guide(folder, brief, content, check, top=False):
    ident = folder.name
    base = "parts/"+ident+"/" if top else ""
    rel = "" if top else "../../"
    mode = brief["mode"]
    definition = ROOT/"config/part_details"/ident/"working.yaml"
    record = {}
    if mode in ("cutout","boards") or not definition.is_file():
        record = yaml.load((folder/"working.yaml").read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    if mode == "cutout":
        data = {k:record[k] for k in ("depth","diameter_cutout","multiple","buffer","radius_cutout","width","height")}
        source = "working_populate.py"
    else:
        data = yaml.safe_load(definition.read_bytes()) if definition.exists() else record
        source = definition.relative_to(ROOT).as_posix() if definition.exists() else "working_oomp_populate.py"
    values = parameters(data)
    if data.get("oobb_type") == "shelf_unit":
        record = yaml.load((folder/"working.yaml").read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        unit_id = data["select"]["unit"]
        matches = [(path, unit) for path in (ROOT/"config").glob("*.yaml")
                   for unit in yaml.safe_load(path.read_bytes()).get("units", []) if unit["id"] == unit_id]
        (config, unit), = matches
        source = data["unit_source"] = config.relative_to(ROOT).as_posix()
        values = {"select.unit": unit_id}
        for key in ("width_mm", "height_mm", "depth_mm", "plywood_only", "plywood_thickness_mm",
                    "thickness_mm", "clearance_mm", "shelf_heights_mm", "full_height_dividers_mm", "dividers", "long_clamps"):
            if key in unit and not (key == "thickness_mm" and unit.get("plywood_only")):
                values[key] = unit[key]
        route = record.get("plywood") or record["assembly"]
        values["panel_count"] = len(route["panels"])
    if mode=="boards":
        for k in ("board_size_mm","mounting_hole_status","mounting_geometry_ready"):
            if k in record:
                values[k]=record[k]
    pieces = sorted((p for p in folder.iterdir() if re.fullmatch("part_[0-9]+",p.name) and p.is_dir()),
                    key=lambda p:int(p.name[5:]))
    run, code = example(folder,brief,data,record,pieces,content["ai"]["instructions"])
    project, part, ai = content["project"], content["part"], content["ai"]
    override = content.get("overrides", {}).get(ident, {})
    plate = plate_dimensions(data)
    form = plate["form"] if plate else ""
    use = override.get("use", part.get("uses", {}).get(form, part.get("use", "")))
    fit = override.get("check", part.get("check", ""))
    downloads = resolve_links(part["links"] + override.get("links", []), ident, folder, base)
    outputs = resolve_links(ai["links"] + override.get("ai_links", []), ident, folder, base)
    links = [("Design", base+"README.md"), ("Edit inputs", rel+source),
             ("Resolved record", base+"working.yaml")]
    if available(ROOT/"parts_source"/ident/"working.yaml"):
        links.append(("Populated record", rel+"parts_source/"+ident+"/working.yaml"))
    if top:
        links.insert(1, ("Part notes", base+"README_AI.md"))
    else:
        links.append(("Project workflow", "../../README_AI.md"))
    if pieces:
        outputs.append((f"First of {len(pieces)} indexed pieces", base+pieces[0].name+"/"))
    fabrication = data.get("fabrication")
    notes = data.get("build_note")
    if not notes and isinstance(fabrication, dict):
        notes = fabrication.get("open_checks")
    source_text = override.get("source", ai["source"])
    action = source_text.replace("{id}", ident).replace("{root}", rel)
    checks = [override.get("verify", ai["verify"]), fit, notes]
    check_text = " ".join(dict.fromkeys(x for x in checks if isinstance(x, str) and x))
    body = template("ai", top=top, ident=ident, links=links, facts=fact_rows(data, values),
                    instruction=run, code=code, source_run=action, check=check_text,
                    outputs=outputs, project=project, ai=ai, plate=plate, render=brief["render"])
    if not top:
        refresh(folder/"README_AI.md", body, check, ident+" · reproduction", project=project)
        human = template("part", use=use, check=fit, downloads=downloads, plate=plate,
                         home=brief["home"], ident=ident, data=data)
        refresh(folder/"README.md", human, check, ident, project=project)
    return body


def main(**kwargs):
    kwargs.setdefault("render", False)
    kwargs.setdefault("check", False)
    content = yaml.safe_load(read(ROOT/"working_ai.yaml"))
    project = content["project"]
    brief = json.loads(read(KIT/"brief.json"))
    check = kwargs["check"]
    featured = project["featured"]
    folders = ROOT/("parts_source" if brief["mode"] == "cutout" else "config/part_details")
    ids = {p.parent.name for p in folders.glob("*/working.yaml")} - set(brief.get("exclude", []))
    ids.update(brief.get("extra", []))
    configured = ids.copy()
    if brief["mode"] == "starter":
        ids = {i for i in ids if (ROOT/"parts"/i/"working.yaml").is_file()}
        if featured is None and ids:
            featured = min(ids)
    unknown = (set(content.get("overrides", {})) | ({featured} if featured else set())) - configured
    if unknown:
        raise ValueError(f"Unknown full IDs {unknown}")
    if featured and featured not in ids:
        raise ValueError(f"Populate {featured} before publishing")
    if kwargs["render"] and brief["render"]:
        if (KIT/"prepare.py").exists():
            subprocess.run([sys.executable, "-B", "showcase/prepare.py"], cwd=ROOT, check=True)
        subprocess.run(brief["render"], cwd=ROOT, check=True)
    scene = project["scene"]
    photo = project.get("photo")
    media = [scene["image"], scene["file"]] if scene else []
    if photo:
        media.extend([photo["image"], photo["original"]])
    for name in media:
        if not available(ROOT/name):
            raise FileNotFoundError(name)
    home = template("overview", project=project,
                    links=resolve_links(project["links"], featured),
                    credits=resolve_links(project["credits"], featured))
    for ident in sorted(ids):
        guide(ROOT/"parts"/ident, brief, content, check)
    refresh(ROOT/brief["home"], home, check, project["title"], photo["image"] if photo else None,
            heading_text=project["title"], project=project)
    root = (guide(ROOT/"parts"/featured, brief, content, check, top=True) if featured
            else template("start", ai=content["ai"]))
    refresh(ROOT/"README_AI.md", root, check, project["title"]+" · reproduction", project=project)
    refresh(ROOT/"AGENTS.md", template("agents", ai=content["ai"]), check, "Project instructions")
    print(f"Checked {len(ids)} designs" if check else f"Published notes for {len(ids)} designs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--render",action="store_true")
    flags.add_argument("--check",action="store_true")
    main(**vars(parser.parse_args()))
