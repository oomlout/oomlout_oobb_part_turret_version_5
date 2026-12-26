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
