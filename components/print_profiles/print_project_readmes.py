"""Show the downloads, printer setup and plates needed to start a print."""
import os
from pathlib import Path
import re
from urllib.parse import quote

import yaml


START = "<!-- oobb-print-projects:start -->"
END = "<!-- oobb-print-projects:end -->"
BLOCK = re.compile(rf"{START}.*?{END}\n?", re.DOTALL)
SECTION = re.compile(r"^## [^\n]+", re.MULTILINE)


def cell(value):
    return " ".join(str(value).split()).replace("|", "\\|").replace("<", "&lt;")


def link(label, path, folder):
    target = Path(os.path.relpath(path, folder)).as_posix()
    return f"[{cell(label)}]({quote(target, safe='/')})"


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)
    return "\n".join(lines)


def printer_line(data):
    setup = data.get("print_setup") or data["makerworld"]
    materials = ", ".join(dict.fromkeys(f["material"] for f in setup["filaments"]))
    return f"{cell(setup['printer'])} · {setup['nozzle_diameter_mm']:g} mm nozzle · {cell(materials)}"


def plate_tables(data, *, project, folder, root, catalogue=False):
    sections = []
    for volume in data["files"]:
        download = link(volume["file"], project / volume["file"], folder)
        rows = []
        for plate in volume["plates"]:
            design = plate["name"]
            if catalogue:
                part = root / "parts" / plate["part_id"]
                if part.is_dir():
                    design = link(plate["name"], part, folder)
            rows.append((plate["plate"], design, plate["printed_pieces"], plate["notes"]))
        sections.extend([f"**{download}**", table(("Plate", "Design", "Pieces", "Print notes"), rows)])
    return "\n\n".join(sections)


def render_part_print_summary(project, folder, repo_root):
    index = project / "plates.yaml"
    if not index.is_file():
        return ""
    data = yaml.safe_load(index.read_bytes())
    return "\n\n".join([
        "### Print plates",
        printer_line(data),
        plate_tables(data, project=project, folder=folder, root=repo_root),
        link("Plate details (YAML)", index, folder),
    ])


def catalogue_readme(data, *, folder, repo_root, existing=""):
    links = "[Plate details (YAML)](plates.yaml)"
    if (repo_root / "README.md").is_file():
        links += " · " + link("Project README", repo_root / "README.md", folder)
    content = "\n\n".join([
        f"# {cell(data['project'])} print projects", printer_line(data),
        "Open a 3MF in Bambu Studio and select the listed plate.",
        "## Plates by file", plate_tables(data, project=folder, folder=folder, root=repo_root, catalogue=True),
        links,
    ])
    return replace_block(existing, content)


def replace_block(text, content, *, before=None, within=None):
    if not within and not before and BLOCK.search(text):
        return BLOCK.sub(lambda _: f"{START}\n{content}\n{END}\n", text, count=1)
    text = BLOCK.sub("", text).rstrip()
    section = re.search(before, text, re.MULTILINE) if before else None
    if within:
        heading = re.search(rf"^## {re.escape(within)}[ \t]*$", text, re.MULTILINE)
        if heading:
            section = SECTION.search(text, heading.end())
        else:
            content = f"## {within}\n\n" + content
    block = f"{START}\n{content}\n{END}\n"
    if section:
        return text[:section.start()].rstrip() + "\n\n" + block + "\n" + text[section.start():] + "\n"
    return (text + "\n\n" if text else "") + block


def update_print_links(repo_root, indexes):
    """Update print sections in READMEs that do not have a project-specific generator."""
    for index in indexes:
        data = yaml.safe_load(index.read_bytes())
        if data["scope"] == "catalogue":
            readme = repo_root / "README.md"
            content = ("The combined 3MFs and plate summary are in "
                       "[`output/main/`](output/main/). Each design has its own printer files in `parts/<id>/`.")
            within = "3D Print"
        else:
            readme = index.parent / "README.md"
            content = render_part_print_summary(index.parent, readme.parent, repo_root)
            within = "Parts"
        if not readme.is_file():
            continue
        text = readme.read_text(encoding="utf-8")
        updated = replace_block(text, content, before=r"^## Assembly[ \t]*$", within=within)
        if updated != text:
            readme.write_text(updated, encoding="utf-8")
