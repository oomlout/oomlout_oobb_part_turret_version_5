<!-- oobb-presentation:start -->
# 9 × 9 OOBB turret build notes

[Editable definition](../../config/part_details/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/working.yaml) · [Resolved geometry](working.yaml) · [Print identities](pieces.json) · [Guide sources](assembly/assembly_manifest.json)

This design uses a 9 × 9 grid and a 6 mm frame and disc. The usable centre is Ø75 mm. The disc itself is Ø95 mm. The running clearance is 0.5 mm across the face rollers and 0.5 mm at each edge roller.

Keep P1 for the frame, P2 for the disc, P3–P6 for upper housings and P7–P10 for lower housings. The lower pieces have three underside nut seats. Each of four guide pairs uses two face rollers and one edge roller. Verify the hardware against [the parts list](assembly/parts.csv).

Run `python action_make_all.py --filter 9_width --slice` from the repository root to rebuild this size. Rebuild without the filter to refresh the [combined print project](../../output/main/README.md). See [build notes](../../README_AI.md).
<!-- oobb-presentation:end -->
