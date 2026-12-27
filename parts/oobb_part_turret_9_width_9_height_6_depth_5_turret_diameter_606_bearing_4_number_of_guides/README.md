<!-- oobb-presentation:start -->
# 9 × 9 OOBB turret

<!-- workshop:start -->
[Open assembly guide](https://oomlout.github.io/oomlout_oobb_part_turret_version_5/parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.html) · [Full assembly guide (PDF)](assembly/assembly_instructions.pdf) · [Print project](working.3mf) · [Print layout](3dpr.stl)

**Before you print** — Keep fasteners clear of the guide path. Try the bearing sample before printing the entire frame.

[Recreate this exact design](README_AI.md) · [Project overview](../../README.md)
<!-- workshop:end -->

[Open assembly viewer](https://oomlout.github.io/oomlout_oobb_part_turret_version_5/parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.html) · [Offline assembly guide (HTML)](https://github.com/oomlout/oomlout_oobb_part_turret_version_5/raw/refs/heads/main/parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.html) · [Full assembly guide (PDF)](https://github.com/oomlout/oomlout_oobb_part_turret_version_5/blob/main/parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.pdf?raw=true)

AI-generated CAD illustrations and instructions. Physical fit is unverified.

## Summary

![Assembled turret](studio.png)

## Details

The 6 mm frame and disc have a 75 mm usable centre. The disc carries M6 holes on the 15 mm grid and M3 holes on the 7.5 mm half-grid. The outer bearing track stays solid. Exposed frame edges and housing edges have a 1.5 mm radius. Flat lands support the housings. The lower housing captures all three vertical nuts.

![Underside showing the recessed M3 and M6 nuts](underside.png)

## Parts

[Complete print layout](3dpr.stl) · [Replacement housing pair](guide_pair.stl) · [One-guide fit sample](guide_fit_sample.stl) · [Parts and hardware CSV](assembly/parts.csv)

The frame pocket opens into the disc aperture along two straight sides and has a rounded outer end. The fixed M6 axle locates the edge bearing. Both housings clear its outer race up to the washer seats. Print one replacement housing pair per guide.

| Item | Quantity |
|---|---:|
| Plate · [P1](part_1/) | 1 |
| Disc · [P2](part_2/) | 1 |
| Upper housing · [P3](part_3/) · [P4](part_4/) · [P5](part_5/) · [P6](part_6/) | 4 |
| Lower housing · [P7](part_7/) · [P8](part_8/) · [P9](part_9/) · [P10](part_10/) | 4 |
| [606 bearing](https://github.com/oomlout/oomp_bearing_version_5/tree/main/parts/hardware_bearing_600_series_606_size_6_mm_id_17_mm_od_6_mm_depth) | 12 |
| M6 washer Ø14 × 1.5 mm, 6 mm bore | 16 |
| [M6 × 20 hex bolt](https://github.com/oomlout/oomp_hardware_bolt_version_5/tree/main/parts/hardware_set_screw_m6_20_mm_length) | 8 |
| [M3 × 25 countersunk screw](https://github.com/oomlout/oomp_hardware_screw_version_5/tree/main/parts/hardware_screw_countersunk_hex_head_black_m3_diameter_25_mm_length) | 8 |
| [M3 nut](https://github.com/oomlout/oomp_hardware_bolt_version_5/tree/main/parts/hardware_nut_m3) | 8 |
| [M6 × 40 hex bolt](https://github.com/oomlout/oomp_hardware_bolt_version_5/tree/main/parts/hardware_set_screw_m6_40_mm_length) | 4 |
| [M6 nut](https://github.com/oomlout/oomp_hardware_bolt_version_5/tree/main/parts/hardware_nut_m6) | 12 |

### Sort the fasteners

| Position | Per guide | Complete turret |
| --- | --- | --- |
| Face rollers | 2 bearings, 2 washers, 2 M6 × 20 bolts, 2 M6 nuts | 8 bearings and 8 washers |
| Edge roller | 1 bearing, 2 washers, 1 M6 × 40 bolt, 1 M6 nut | 4 bearings and 8 washers |
| Frame joint | 2 M3 × 25 countersunk screws and 2 M3 nuts | 8 screws and 8 nuts |

A washer separates each printed surface from a bearing. Use the small fit sample to check one guide before committing to the complete plate. The sample and replacement pair are optional.

![Exploded production assembly](exploded.png)

### Print plates

Bambu Lab P1S · 0.4 mm nozzle · PLA

**[working.3mf](working.3mf)**

| Plate | Design | Pieces | Print notes |
| --- | --- | --- | --- |
| 1 | 9 x 9 turret | 10 | Black disc, teal frame and eight teal housings. |

[Plate details (YAML)](plates.yaml)

## Assembly

[Open assembly viewer](https://oomlout.github.io/oomlout_oobb_part_turret_version_5/parts/oobb_part_turret_9_width_9_height_6_depth_5_turret_diameter_606_bearing_4_number_of_guides/assembly/assembly_instructions.html) · [Printable booklet](assembly/assembly_instructions.pdf) · [Clearance model](guide_clearance.scad)

The first four illustrations show one guide. Repeat for all four stations. Two recessed M3 countersunk screws join the housings to the frame. The M6 edge axle passes through both housings and the bearing.

**1. Identify the housings**

Set out the four guide pairs. Each lower housing has three hex recesses on its outside face.

[P3](part_3/) · [P4](part_4/) · [P5](part_5/) · [P6](part_6/) · [P7](part_7/) · [P8](part_8/) · [P9](part_9/) · [P10](part_10/)

[![Identify the housings](assembly/cards/step_01.png)](assembly/render/raw/step_01.png)

**2. Load the face-axle nuts**

Press one M6 nut into the side opening of every upper and lower housing.

[![Load the face-axle nuts](assembly/cards/step_02.png)](assembly/render/raw/step_02.png)

**3. Fit the face rollers**

For each of the eight face rollers, pass an M6 × 20 hex bolt through a 606 bearing and one washer. Screw it into the side nut. Keep the washer against the printed housing.

[![Fit the face rollers](assembly/cards/step_03.png)](assembly/render/raw/step_03.png)

**4. Load the lower housings**

Insert two M3 joining nuts and one M6 edge-axle nut into the underside of each lower housing.

[![Load the lower housings](assembly/cards/step_04.png)](assembly/render/raw/step_04.png)

**5. Seat the frame and disc**

Set the frame on the four lower housings with their mounting holes aligned. Centre the disc in the opening with its underside on the face rollers.

[P1](part_1/) · [P2](part_2/)

[![Seat the frame and disc](assembly/cards/step_05.png)](assembly/render/raw/step_05.png)

**6. Stack the edge rollers**

At each station, sandwich the 606 edge bearing between two washers. Seat the washers in the circular housing recesses, align the round M6 axle hole and close the upper housing onto the frame.

[![Stack the edge rollers](assembly/cards/step_06.png)](assembly/render/raw/step_06.png)

**7. Join the guides**

Pass an M6 × 40 bolt through each edge roller into its captive M6 nut. Seat two M3 × 25 countersunk screws in the upper housing and tighten them into the lower M3 nuts.

[![Join the guides](assembly/cards/step_07.png)](assembly/render/raw/step_07.png)

**8. Check the running fit**

Turn the disc a full revolution. Check all eight face rollers and four edge rollers for binding. Confirm the housings sit flat.

[![Check the running fit](assembly/cards/step_08.png)](assembly/render/raw/step_08.png)
<!-- oobb-presentation:end -->
