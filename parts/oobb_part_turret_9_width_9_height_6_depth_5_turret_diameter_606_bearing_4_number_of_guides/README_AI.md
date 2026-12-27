<!-- oobb-presentation:start -->
# 9 × 9 OOBB turret build notes

<!-- workshop:start -->
## Recreate this design

[Design](README.md) · [Edit inputs](../../config/part_details/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Resolved record](working.yaml) · [Populated record](../../parts_source/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Project workflow](../../README_AI.md)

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

[Layout SCAD](3dpr.scad) · [Layout STL](3dpr.stl) · [Printer project](working.3mf) · [Plate assignments](plates.yaml) · [Assembly PDF](assembly/assembly_instructions.pdf) · [First of 10 indexed pieces](part_1/)
<!-- workshop:end -->

[Editable definition](../../config/part_details/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Resolved geometry](working.yaml) · [Print identities](pieces.json) · [Guide sources](assembly/assembly_manifest.json)

This design uses a 9 × 9 grid and a 6 mm frame and disc. The usable centre is Ø75 mm. The disc itself is Ø95 mm. The running clearance is 0.5 mm across the face rollers and 0.5 mm at each edge roller.

Keep P1 for the frame, P2 for the disc, P3–P6 for upper housings and P7–P10 for lower housings. The lower pieces have three underside nut seats. Each of four guide pairs uses two face rollers and one edge roller. Verify the hardware against [the parts list](assembly/parts.csv).

Run `python action_make_all.py --filter 9_width --slice` from the repository root to rebuild this size. Rebuild without the filter to refresh the [combined print project](../../output/main/README.md). See [build notes](../../README_AI.md).
<!-- oobb-presentation:end -->
