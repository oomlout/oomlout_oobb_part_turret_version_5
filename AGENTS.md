# OOBB turret project

- Define each turret in `config/part_details/<full-id>/working.yaml`. Keep the shared 606 recipe in `working_oomp_populate.py` and materialize its record with `working_oomp.py`. Run `python action_make_all.py --slice` for the full CAD, drawings, numbered prints, renders, assembly guides, READMEs and Bambu Studio validation. Use `python working.py --assembly-only` to rebuild the guides from existing geometry.
- Use verbose multiline dictionaries. Pass editable options through named routines with `**kwargs`. Put defaults at the top of the routine that owns them.
- Keep the taxonomy in the order `oobb, part, turret, width, height, depth, turret_diameter, bearing, number_of_guides`. Width, height and usable turret diameter are in OOBB units. Depth is in millimetres and is shared by the plate and disc.
- Define the guide and frame cutout once per bearing type. Set each turret's guide positions by side. Include one upper and one lower housing per guide in every print layout.
- Use an M6 washer with 14 mm outside diameter and 1.5 mm thickness at every printed-part-to-bearing interface.
- Generate one plate per design using the production STL. Keep the black disc, teal frame and eight teal housings separately selectable. Write the combined files and compact summary in `output/main/`. Store each design's 3MF and `plates.yaml` alongside its STL. Include the download, printer and plate choice under **Parts** in the part README. Keep the source hashes and slice results in YAML.
- Publish the three assembly viewers on GitHub Pages and link them from the catalogue and part READMEs. Page 1 is the cover. Page 3 is the printed and OOMP inventory. Use the four-step layout and keep the workshop padding before the back cover.
- Keep the full OOMP ID and a byte-identical `3dpr.stl` copy in each `navigation_oobb` taxonomy leaf. Run `python -m unittest discover -s tests` to check the geometry and build entry points.

[Publishing guide](presentation/README.md) · [Shared print workflow](https://github.com/oomlout/oomlout_oobb_version_5/blob/main/presentation/PRINT_PROJECTS.md)

<!-- workshop:start -->
## OOBB documentation and scenes

Start at [README_AI.md](README_AI.md) and open the matching full ID under `parts/`. Read its inputs before editing. Edit the full-ID YAML in `config/part_details/` and preserve its taxonomy. Keep physical piece numbers stable. Use named lists, explicit append calls and editable kwargs defaults. Run populate, working_oomp and the affected working stages through the project build.

Verify the disc diameter, the four guide positions and the clearance above and below the rim. Check the whole travel under light hand pressure.

Use teal as the primary OOBB plate colour, black second and sunflower yellow third. Never use white for OOBB plates. Show OOBB mounting plates and adapters at real hole centres. Use wood screws with matching cosmetic adapters and caps on wall-mounted tool holders. Check bolt heads, nuts and the full path of moving parts for interference.

Keep real workshop photos first. Show the actual assembly in use in Blender and identify illustrative props. Use sourced OOMP hex bolts for M6, countersunk M3 screws in countersinks and M3 socket caps on flat seats. Keep general plates mechanical. Record model origins and check scale, seating and clearance.

Edit [working_ai.yaml](working_ai.yaml) for prose, links and optional full-ID overrides. Keep geometry in the design records. For shared layout changes edit the [OOBB base templates](https://github.com/oomlout/oomlout_oobb_version_5/tree/main/presentation/workshop/templates) and sync the local copies. Keep project-specific notes outside generated sections.

Install `showcase/requirements.txt`. Refresh with `python working_showcase.py` or add `--render` after a scene edit. Run `python working_showcase.py --check` and test the changed ID's Python example. Publish individual files.
<!-- workshop:end -->
