"""Publish editable OOBB turret print projects from the populated production layouts."""
import argparse
from pathlib import Path
import sys

import numpy as np
import trimesh
import yaml
import working_pieces

from working_oomp_populate import build_oomp_id, get_active_parts

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "components/print_profiles"))
from project_summary import SummaryPlate
from print_projects import publish_print_projects, slice_print_projects


def turret_plate(record):
    part_id = build_oomp_id(record)
    folder = ROOT / "parts" / part_id
    materialized = yaml.safe_load((folder / "working.yaml").read_bytes())
    source = folder / "3dpr.stl"
    design = materialized["oobb_details"]
    width, height = design["width"], design["height"]
    frame_size = np.array([width, height]) * design["pitch_mm"] - design["plate_edge_reduction_mm"]
    bodies = trimesh.load_mesh(source).split(only_watertight=False, repair=False)
    groups = {"outer_plate": [], "disc": [], "top_clamp": [], "bottom_clamp": []}
    for body in bodies:
        centre = body.bounds.mean(axis=0)
        if np.allclose(centre[:2], 0, atol=.02):
            key = "outer_plate" if np.allclose(body.extents[:2], frame_size, atol=.02) else "disc"
        elif centre[0] > frame_size[0] / 2:
            key = "top_clamp"
        elif centre[1] > frame_size[1] / 2:
            key = "bottom_clamp"
        else:
            raise ValueError(f"Unrecognized body in the production plate for {part_id}")
        groups[key].append(body)
    counts = {key: len(items) for key, items in groups.items()}
    if counts != materialized["plate_3dpr_contents"]:
        raise ValueError(f"Production STL bodies differ from the printable BOM for {part_id}: {counts}")
    labels = {"outer_plate": "Frame", "disc": "Rotating disc", "top_clamp": "Upper housing", "bottom_clamp": "Lower housing"}
    pieces = []
    filaments = []
    for key, bodies in groups.items():
        bodies.sort(key=lambda body: tuple(body.bounds[0, :2]))
        for number, body in enumerate(bodies, 1):
            label = labels[key] if len(bodies) == 1 else f"{labels[key]} ({number} of {len(bodies)})"
            pieces.append((label, body))
            filaments.append(1 if key == "disc" else 2)
    return SummaryPlate(
        part_id=part_id,
        name=f"{width} x {height} turret",
        notes="Black disc, teal frame and eight teal housings.",
        pieces=pieces,
        source_stls=[source.relative_to(ROOT).as_posix()],
        filaments=filaments,
        keep_layout=True,
    )


def main(**kwargs):
    kwargs.setdefault("filter", "")
    kwargs.setdefault("slice_profiles", False)
    kwargs.setdefault("publish_readme", True)
    plates = []
    for record in get_active_parts():
        if kwargs["filter"] in build_oomp_id(record):
            plate = turret_plate(record)
            working_pieces.export(plate=plate)
            plates.append(plate)
    indexes = publish_print_projects(
        plates=plates, template=ROOT / "source_file/print_profiles/default.3mf",
        repo_root=ROOT, title="OOBB 606-bearing turrets",
        description="One named plate per OOBB rotary frame size. Each plate prints a complete set of frame, disc and upper and lower 606-bearing housings.",
        full_catalogue=not kwargs["filter"],
    )
    if kwargs["slice_profiles"]:
        slice_print_projects(indexes)
    if kwargs["publish_readme"]:
        from turret_assembly import refresh_print_readmes

        refresh_print_readmes(filter=kwargs["filter"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filter", default="", help="Refresh matching part projects only")
    parser.add_argument("--slice", action="store_true", dest="slice_profiles", help="Test every resulting plate in Bambu Studio")
    main(**vars(parser.parse_args()))
