"""Match permanent print numbers to individual objects on the turret plate."""
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
import trimesh
import yaml

import working_printed_pieces as printed
from working_piece_views import view

ROOT = Path(__file__).resolve().parent
ENTRIES = {
    "frame": "frame();",
    "rotor": "disc();",
    "upper": "translate([-boss_height/2,-clamp_length/2,0]) upper_on_bed();",
    "lower": "rotate([0,0,90]) translate([-boss_height/2,-clamp_length/2,0]) lower_on_bed();",
}
TEAL = (0, 177/255, 183/255)
BLACK = (.10, .10, .10)


def export(**kwargs):
    plate = kwargs["plate"]
    root = Path(kwargs.get("root", ROOT))
    folder = root / "parts" / plate.part_id
    source = folder / "3dpr.stl"
    digest = printed.digest(source)
    scad = source.with_suffix(".scad").read_text(encoding="utf-8").rstrip()
    if not scad.endswith("print_layout();"):
        raise ValueError(f"Missing production layout in {folder.name}")
    record = yaml.safe_load((folder / "working.yaml").read_bytes())
    specs = sorted(record["printed_pieces"], key=lambda spec: spec["index"])
    rows = printed.describe(folder, specs)
    bodies = dict(plate.pieces)
    if Counter(r["name"] for r in rows) != Counter(name for name, _ in plate.pieces):
        raise ValueError(f"Printable objects disagree with {folder.name}")
    for row, spec in zip(rows, specs, strict=True):
        key = row["role"]
        label = row["name"]
        leaf = folder / row["folder"]
        leaf.mkdir(exist_ok=True)
        mesh = bodies[label].copy()
        if not mesh.is_volume or abs(mesh.bounds[0, 2]) > .001:
            raise ValueError(f"Invalid print body {label}")
        origin = mesh.bounds.mean(axis=0)
        origin[2] = 0
        mesh.apply_translation(-origin)
        mesh.export(leaf / "3dpr.stl")
        check = trimesh.load_mesh(leaf / "3dpr.stl")
        if not check.is_volume or not np.allclose(check.triangles, mesh.triangles, rtol=0, atol=.00001):
            raise ValueError(f"Changed geometry for {leaf}")
        child = scad.removesuffix("print_layout();") + ENTRIES[key] + "\n"
        (leaf / "3dpr.scad").write_text(child, encoding="utf-8", newline="\n")
        row.update(copy=spec["copy"], origin_mm=origin.tolist(),
                   source=source.relative_to(root).as_posix(), source_sha256=digest,
                   stl_sha256=printed.digest(leaf / "3dpr.stl"))
        (leaf / "piece.yaml").write_text(yaml.safe_dump(row, sort_keys=False), encoding="utf-8")
        view(objects=[(mesh, BLACK if key == "rotor" else TEAL)],
             eye=(.56, -.78, 1.25), size=600, path=leaf / "3dpr.png")
    return printed.write_exports(folder, rows)


def main(**kwargs):
    selected = kwargs.get("filter", "")
    from working_3mf import turret_plate, get_active_parts, build_oomp_id
    for record in get_active_parts():
        if selected in build_oomp_id(record):
            export(plate=turret_plate(record))


def index_book(**kwargs):
    folder = kwargs["folder"]
    data = kwargs["data"]
    project_url = data["book"]["project_url"]
    data["book"]["holder_url"] = project_url + "/tree/main/parts/" + folder.name
    record = yaml.safe_load((folder / "working.yaml").read_bytes())
    rows = json.loads((folder / "pieces.json").read_bytes())
    grouped = defaultdict(list)
    for row, spec in zip(rows, sorted(record["printed_pieces"], key=lambda s: s["index"]), strict=True):
        if (any(row[k] != v for k, v in spec.items()) or
                row["source_sha256"] != data["print_layout_sha256"] or
                row["stl_sha256"] != printed.digest(folder / row["folder"] / "3dpr.stl")):
            raise ValueError(f"Rebuild the printed pieces for {folder.name}")
        part = printed.book_part(row, project_url)
        part["name"] = f'P{row["index"]} {row["name"]}'
        grouped[part["key"]].append(part)
    if set(grouped) != set(data["printed_keys"]):
        raise ValueError("Unexpected printed roles")
    hardware = {}
    for key, part in data["parts"].items():
        if key in grouped:
            if len(grouped[key]) != part["quantity"]:
                raise ValueError(f"Wrong quantity of {key}")
            part["pieces"] = grouped[key]
        else:
            hardware[key] = dict(id=part["id"], quantity=part["quantity"])
    if hardware != record["hardware"]:
        raise ValueError(f"Hardware disagrees with definition for {folder.name}")
    used = Counter()
    for step in data["steps"]:
        step["pieces"] = {}
        for key, count in step["loose_parts"].items():
            if key in grouped:
                step["pieces"][key] = grouped[key][used[key]:used[key]+count]
            used[key] += count
    if used != {k: part["quantity"] for k, part in data["parts"].items()}:
        raise ValueError("Step quantities do not reconcile")


if __name__ == "__main__":
    main()
