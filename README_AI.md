<!-- oobb-presentation:start -->
# Rebuild the 606-bearing turrets

<!-- workshop:start -->
## Recreate the featured design

[Design](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/README.md) · [Part notes](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/README_AI.md) · [Edit inputs](config/part_details/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Resolved record](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Populated record](parts_source/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml)

Full ID `oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides`

Input | Value
---|---
`parameters.width` | `9`
`parameters.height` | `9`
`parameters.depth` | `6`
`parameters.turret_diameter` | `5`
`parameters.bearing` | `606`
`parameters.number_of_guides` | `4`
`parameters.guide_angles_by_side.east` | `[0]`
`parameters.guide_angles_by_side.north` | `[90]`
`parameters.guide_angles_by_side.west` | `[180]`
`parameters.guide_angles_by_side.south` | `[270]`
`parameters.disc_to_frame_gap_mm` | `1`
`parameters.bearing_running_clearance_mm` | `0.5`
`parameters.face_contact_mm` | `3`
`parameters.station_rotation_deg` | `0`

Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters.

```python
from pathlib import Path
import subprocess
import shutil

part = Path("parts") / "oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides"
output = Path("build") / "recreate" / part.name
output.mkdir(parents=True, exist_ok=True)
cad = shutil.which("openscad")
if not cad:
    raise FileNotFoundError("OpenSCAD")
files = [
    '3dpr.scad',
    'part_1/3dpr.scad',
    'part_2/3dpr.scad',
    'part_3/3dpr.scad',
    'part_4/3dpr.scad',
    'part_5/3dpr.scad',
    'part_6/3dpr.scad',
    'part_7/3dpr.scad',
    'part_8/3dpr.scad',
    'part_9/3dpr.scad',
    'part_10/3dpr.scad',
]
for name in files:
    dst = output / Path(name).with_suffix(".stl")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([cad, "-o", str(dst), str(part / name)], check=True)
    assert dst.stat().st_size > 84, dst
```

To rebuild from the editable definition, run `python action_make_all.py --filter oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides` from the repository root. This updates published files and can also refresh shared indexes.

**Check the result** — Verify the disc diameter, the four guide positions and the clearance above and below the rim. Check the whole travel under light hand pressure. Keep fasteners clear of the guide path. Try the bearing sample before printing the entire frame.

[Layout SCAD](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/3dpr.scad) · [Layout STL](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/3dpr.stl) · [Printer project](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.3mf) · [Plate assignments](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/plates.yaml) · [Assembly PDF](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.pdf) · [First of 10 indexed pieces](parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/part_1/)

## Rebuild the documentation

Edit the full-ID YAML in `config/part_details/` and preserve its taxonomy.

Edit [working_ai.yaml](working_ai.yaml) for descriptions, links and individual design notes. The [templates](showcase/templates/) control the layout. Install the documentation dependencies with `python -m pip install -r showcase/requirements.txt`.

Each design has its own `parts/<full-id>/README_AI.md`. Run `python working_showcase.py` to refresh the workshop sections and `python working_showcase.py --check` to detect drift. Run `python working_showcase.py --render` to rebuild the [Blender scene](showcase/workshop.blend).
<!-- workshop:end -->

Edit the [per-size definitions](config/part_details/) and keep the full taxonomy ID as the directory name. The [populate stage](working_populate.py) checks the numbered copies. [The common guide recipe](working_oomp_populate.py) defines the bearing cutout once for all sizes. [Materialization](working_oomp.py) resolves each parent identity.

Run `python action_make_all.py --slice` for CAD, drawings, individual prints, 3MFs, assembly books and the catalogue. The [print stage](working_3mf.py) matches each physical body to the definition. Never change a published piece number to match a new plate ordering. All four guides share the same 606 profile.

Use `python action_generate_readmes.py` to republish books with the existing illustrations. The publisher compares the scene, renderer, CAD, production layout and illustration hashes before reuse. Use the full build for geometry changes. Run `python -m unittest discover -s tests` and `python action_check_viewers.py` before publishing.

[Build instructions](presentation/README.md) · [Assembly and print files](README.md) · [Combined plates](output/main/README.md)
<!-- oobb-presentation:end -->
