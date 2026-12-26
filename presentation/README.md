# Turret assembly publishing

Run commands from the project root. Blender and OpenSCAD must be on PATH. The Python build uses the OOBB v5 and OOMP environments, NumPy, trimesh, manifold3d, Shapely, Matplotlib, Pillow, ReportLab, svglib, PyMuPDF and PyYAML.

| Command | Output |
|---|---|
| `python action_make_all.py --slice` | Build all three projects, numbered prints, validated plates, assembly books, rebuild notes and navigation. |
| `python action_generate_readmes.py` | Refresh the books and READMEs from unchanged scenes. The command stops if inputs or illustrations have changed. |
| `python action_check_viewers.py` | Check the offline books and both downloads with Playwright Chromium. Add `--live` after GitHub Pages deploys. |
| `python working.py` | Rebuild the three part definitions, drawings, print files, studio views and assembly publications. |
| `python working.py --slice` | Run the full release build and validate the combined and per-design 3MFs in Bambu Studio. |
| `python working.py --geometry-only` | Rebuild the CAD, STLs, fit samples and print projects. Skip the assembly render and booklet build. |
| `python working.py --assembly-only` | Render and publish the assembly books from the current part records and geometry. |
| `python working.py --filter 9_width` | Rebuild the 9 × 9 part and update its publications. |
| `python working_3mf.py --slice` | Rebuild the [complete P1S project](../output/main/working.3mf) and one editable project per turret, slice every plate and record results in the adjacent YAML indexes. |
| `python -m unittest discover -s tests` | Check the geometry, print meshes, bolt stack, nut seats and housing lands. |

Edit [per-size dimensions and print identities](../config/part_details/) and keep the common 606 guide in the [populate recipe](../working_oomp_populate.py). The [publisher](../turret_assembly.py) places the production meshes, checks their volumes against the STL and counts each physical item once. It generates the catalogue and part READMEs and places a verified copy of the printable STL beside the OOMP ID at each navigation leaf. The book, step cards, page previews and validation report live in each part’s `assembly/` folder.

The numbered piece exports use VTK. Install it and the browser checks with `python -m pip install vtk playwright` and `python -m playwright install chromium`. Each standalone OpenSCAD contains the parent dimensions and a single print entry. The production exporter rebuilds the solid after binary STL rounding. For repeatable checks use the same exporter as the [individual print tests](../tests/test_individual_prints.py).

The book lists the ten individually linked prints on page 3. The saved HTML includes the PDF and parts CSV. Direct links point to GitHub. Printed short codes depend on the separate OOMP redirect catalogue. The manifest records hashes of text inputs with LF endings and binary files as published.

The 3MF adapter uses the frame options and printable quantities in each materialized record. Each plate retains the production STL layout, with one teal frame, one black disc, four upper teal housings and four lower teal housings. The combined 3MF and its compact summary live in `output/main/`. Each `parts/<id>/` contains its editable `working.3mf` and `plates.yaml` beside the STL. The part README links the 3MF and gives the printer setup, plate number and piece count. The YAML records the source hashes, colour assignments and slice results. A filtered build refreshes the selected per-design projects. [3MF adapter](../working_3mf.py) · [Writer dependencies](../components/print_profiles/requirements.txt) · [Print summary](../output/main/README.md)

The earlier 7 × 7 project is retained as a reference with its original 15% infill preset. [Original 7 × 7 3MF](../source_file/print_profiles/turret-7x7-original.3mf)

The booklet uses landscape A4 pages in reading order. The cover is page 1, the printed and purchased parts share page 3, and the instructions use four panels per page. A Build notes sheet completes the signature before the back cover. GitHub Pages serves the same book and opens the viewer on the cover. Use booklet imposition once when printing folded copies. [OOBB assembly guide](https://github.com/oomlout/oomlout_oobb_version_5/blob/main/ASSEMBLY_INSTRUCTIONS_GUIDE.md)

The inventory links the matching OOMP bolt, nut and bearing records. The washer is specified by its 6 mm bore, 14 mm outside diameter and 1.5 mm thickness. The project stores the original Oomlout vector logo alongside the booklet generator. [Oomlout logo source](https://github.com/oomlout/oomlout_media/blob/main/logos/logo_vector_unshaded/oomlout-LOGO-unshaded-vector.svg)
