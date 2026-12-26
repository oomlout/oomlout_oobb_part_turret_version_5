"""Publish independently addressable physical pieces within an OOMP design."""
from pathlib import Path
import hashlib
import json
import re

import yaml
from oomp_labels import printed_codes

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def links(parent, index):
    """Suffix the existing identifiers. A piece has no independent OOMP hash."""
    if type(index) is not int or index < 1:
        raise ValueError("A piece needs a positive integer index")
    alpha, phrase = printed_codes(parent)
    codes = dict(a=alpha, bip=phrase, md5=parent["md5_6"],
                 oomp=parent.get("short_code") or parent.get("oomp_id") or parent["id"])
    result = {}
    for key, value in codes.items():
        if not value or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", str(value)):
            raise ValueError(f"Invalid {key} identifier for {parent['id']}")
        result[key] = f"https://oom.lt/{key}/{value}_{index}"
    if any(len(url.rsplit("/", 1)[1]) > 255 for url in result.values()):
        raise ValueError("Indexed code exceeds the redirect router limit")
    return result


def describe(folder, pieces):
    parent = yaml.safe_load((folder / "working.yaml").read_bytes())
    if parent["id"] != folder.name:
        raise ValueError(f"Parent ID mismatch in {folder}")
    from oomp_labels import digest_for
    parent.setdefault("md5_6",digest_for(parent["id"])[:6])
    rows = []
    seen = set()
    # Preserve the identity even if an individual leaf was accidentally removed.
    manifest = folder / "pieces.json"
    previous_roles = ({row["index"]: row["role"] for row in json.loads(manifest.read_bytes())}
                      if manifest.exists() else {})
    for spec in pieces:
        index = spec["index"]
        urls = links(parent, index)
        if index in seen:
            raise ValueError(f"Duplicate piece index {index}")
        seen.add(index)
        role = spec["role"]
        if not re.fullmatch(r"[a-zA-Z0-9_]+", role):
            raise ValueError(role)
        if previous_roles.get(index, role) != role:
            raise ValueError(f"Refusing to reassign part_{index}")
        label = spec.get("name") or role.replace("_", " ").capitalize()
        leaf = folder / f"part_{index}"
        if leaf.is_symlink() or (hasattr(leaf, "is_junction") and leaf.is_junction()):
            raise ValueError(leaf)
        if leaf.exists() and any(leaf.iterdir()):
            previous = yaml.safe_load((leaf/"piece.yaml").read_bytes())
            if (previous["parent"], previous["role"], previous["index"]) != (folder.name, role, index):
                raise ValueError(f"Refusing to reassign {leaf}")
        rows.append(dict(parent=folder.name, index=index, role=role, name=label,
                         folder=leaf.name, plate=spec.get("plate", 1), links=urls))
    if previous_roles.keys() - seen:
        raise ValueError(f"Review retired piece before rebuilding: {folder}")
    for old in folder.glob("part_*/piece.yaml"):
        if old.parent.name not in {r["folder"] for r in rows}:
            raise ValueError(f"Review retired piece before rebuilding: {old}")
    return rows


def write_exports(folder, rows):
    for row in rows:
        leaf = folder / row["folder"]
        urls = row["links"]
        text = f"""# {row['name']}

[Complete design and assembly](../) · Piece {row['index']} · Plate {row['plate']}

[<img src="3dpr.png" width="320" alt="{row['name']}">](3dpr.png)

[Printable STL](3dpr.stl) · [OpenSCAD source](3dpr.scad) · [Piece record](piece.yaml)

Use the parent plate for the complete set. This file contains one piece in print orientation. Short links need the separate OOMP redirect index.

| Code | Short link |
| --- | --- |
"""
        for key, title in (("a", "Alpha (6 characters)"), ("bip", "BIP39 (4 words)"), ("md5", "MD5"), ("oomp", "OOMP")):
            text += f"| {title} | [{urls[key].removeprefix('https://')}]({urls[key]}) |\n"
        (leaf/"README.md").write_text(text, encoding="utf-8")
    (folder/"pieces.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    return rows


def book_part(row, project_url):
    """Build a standalone record for both the Parts sheet and step panels."""
    identity = f"{row['parent']}/{row['folder']}"
    url = row["links"]["a"]
    return dict(key=row["role"], id=identity, name=row["name"], quantity=1,
                index=row["index"], md5_6_alpha=url.rsplit("/", 1)[1],
                short_url=url, short_label=url.removeprefix("https://"),
                links=row["links"], identity_source=f"{project_url}/tree/main/parts/{identity}")
