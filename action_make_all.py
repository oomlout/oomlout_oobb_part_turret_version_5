"""Build turret CAD, numbered prints, plates, assembly books and documentation."""
import argparse


def main(**kwargs):
    kwargs.setdefault("run_solidcraft", False)
    kwargs.setdefault("export_extras", True)
    kwargs.setdefault("export_stl", True)
    kwargs.setdefault("verify_solidcraft", False)
    kwargs.setdefault("run_print_projects", True)
    kwargs.setdefault("publish_assembly", True)
    import working
    return working.main(**kwargs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slice", dest="slice_profiles", action="store_true")
    parser.add_argument("--filter", default="")
    parser.add_argument("--solidcraft", dest="run_solidcraft", action="store_const",
                        const="working_scad", default=False)
    main(**vars(parser.parse_args()))
    import working_showcase
    working_showcase.main(render=True)
