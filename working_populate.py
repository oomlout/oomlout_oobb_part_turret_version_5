"""Read the editable per-turret catalogue, including permanent print identities."""
from pathlib import Path
from collections import Counter

import yaml

ROOT = Path(__file__).resolve().parent
DEFINITIONS = ROOT / "config/part_details"


def definitions(**kwargs):
    folder = Path(kwargs.get("definitions", DEFINITIONS))
    designs = []
    for path in sorted(folder.glob("*/working.yaml")):
        record = yaml.safe_load(path.read_bytes())
        if record["id"] != path.parent.name:
            raise ValueError(f"Definition directory disagrees with {path}")
        specs = record["printed_pieces"]
        if sorted(spec["index"] for spec in specs) != list(range(1, len(specs) + 1)):
            raise ValueError(f"Invalid print indexes in {path}")
        count = record["parameters"]["number_of_guides"]
        roles = {"frame": 1, "rotor": 1, "upper": count, "lower": count}
        expected = Counter((role, copy) for role, n in roles.items() for copy in range(1, n + 1))
        if Counter((spec["role"], spec["copy"]) for spec in specs) != expected:
            raise ValueError(f"Printed copies do not match guide count in {path}")
        designs.append(record)
    if not designs:
        raise ValueError(f"No turret definitions under {folder}")
    return sorted(designs, key=lambda d: d["parameters"]["width"], reverse=True)


def main(**kwargs):
    from working_oomp_populate import main as populate
    return populate(**kwargs)


if __name__ == "__main__":
    main()
