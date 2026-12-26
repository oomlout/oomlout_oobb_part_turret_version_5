<!-- oobb-presentation:start -->
# Rebuild the 606-bearing turrets

Edit the [per-size definitions](config/part_details/) and keep the full taxonomy ID as the directory name. The [populate stage](working_populate.py) checks the numbered copies. [The common guide recipe](working_oomp_populate.py) defines the bearing cutout once for all sizes. [Materialization](working_oomp.py) resolves each parent identity.

Run `python action_make_all.py --slice` for CAD, drawings, individual prints, 3MFs, assembly books and the catalogue. The [print stage](working_3mf.py) matches each physical body to the definition. Never change a published piece number to match a new plate ordering. All four guides share the same 606 profile.

Use `python action_generate_readmes.py` to republish books with the existing illustrations. The publisher compares the scene, renderer, CAD, production layout and illustration hashes before reuse. Use the full build for geometry changes. Run `python -m unittest discover -s tests` and `python action_check_viewers.py` before publishing.

[Build instructions](presentation/README.md) · [Assembly and print files](README.md) · [Combined plates](output/main/README.md)
<!-- oobb-presentation:end -->
