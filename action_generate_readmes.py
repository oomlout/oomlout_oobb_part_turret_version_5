"""Rebuild turret guides and pages when the checked publication scenes match."""
import argparse

import turret_assembly


def main(**kwargs):
    selected = kwargs.get("filter", "")
    turret_assembly.main(filter=selected, reuse_renders=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filter", default="")
    main(**vars(parser.parse_args()))
    import working_showcase
    working_showcase.main()
