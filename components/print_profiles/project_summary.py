"""Write editable Bambu project summaries from ordered (plate name, printable pieces) pairs."""
import io
import hashlib
import json
import math
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import numpy as np
import yaml
from PIL import Image, ImageDraw
from p1s_print_kit import CORE, add_printable_copy, validate_kit_archive

ET.register_namespace("", CORE)
PLATES_PER_FILE = 9


@dataclass
class SummaryPlate:
    part_id: str
    name: str
    pieces: list
    source_stls: list[str]
    notes: str
    filaments: list[int] = field(default_factory=list)
    keep_layout: bool = False

    def slots(self):
        if self.filaments and len(self.filaments) != len(self.pieces):
            raise ValueError(f"Supply one filament slot per piece on {self.name}")
        return self.filaments or [1] * len(self.pieces)


def member(name):
    """Fixed member dates make rebuilds and YAML archive hashes repeatable."""
    info = ZipInfo(name)
    info.compress_type = ZIP_DEFLATED
    return info


def core(tag):
    return f"{{{CORE}}}{tag}"


def geometry(mesh):
    node = ET.Element(core("mesh"))
    vertices = ET.SubElement(node, core("vertices"))
    for x, y, z in mesh.vertices:
        ET.SubElement(vertices, core("vertex"), x=f"{x:.8f}", y=f"{y:.8f}", z=f"{z:.8f}")
    faces = ET.SubElement(node, core("triangles"))
    for a, b, c in mesh.faces:
        ET.SubElement(faces, core("triangle"), v1=str(a), v2=str(b), v3=str(c))
    return node


def arrange(pieces, bed, excluded, height):
    """Centre one row or column on a rectangular bed; keep 6 mm between parts."""
    extents = np.array([mesh.extents for _, mesh in pieces])
    if (extents[:, 2] > height).any():
        raise ValueError("Object exceeds printable height")
    for axis in (0, 1):
        span = extents[:, axis].sum() + 6 * (len(pieces) - 1)
        cursor = (bed[axis] - span) / 2
        positions = []
        for size in extents[:, :2]:
            low = (bed - size) / 2
            low[axis] = cursor
            high = low + size
            if (low < 3).any() or (high > bed - 3).any():
                break
            if any(np.all(high > a) and np.all(low < b) for a, b in excluded):
                break
            positions.append(low)
            cursor += size[axis] + 6
        if len(positions) == len(pieces):
            return positions
    raise ValueError("No clear row or column fits the complete plate")


def xy(points):
    return np.array([list(map(float, point.split("x"))) for point in points])


def production_layout(pieces, bed, excluded, height):
    """Keep a prearranged print STL together, including pieces nested in real openings."""
    import shapely
    bounds = np.array([mesh.bounds for _, mesh in pieces])
    if np.any(abs(bounds[:, 0, 2]) > .01) or np.any(bounds[:, 1, 2] > height):
        raise ValueError("Production pieces must fit the printer height and start on the bed")
    lows, highs = bounds[:, 0, :2], bounds[:, 1, :2]
    shift = (bed - highs.max(axis=0) - lows.min(axis=0)) / 2
    if np.any(lows + shift < 3) or np.any(highs + shift > bed - 3):
        raise ValueError("Source plate exceeds the printable bed margin")
    outlines = {}
    def outline(index):
        if index not in outlines:
            mesh = pieces[index][1]
            triangles = mesh.triangles[mesh.face_normals[:, 2] > 1e-8, :, :2]
            outlines[index] = shapely.union_all(shapely.polygons(triangles))
        return outlines[index]
    for i, (low, high) in enumerate(zip(lows, highs)):
        if any(np.all(high + shift > a) and np.all(low + shift < b) for a, b in excluded):
            raise ValueError(f"Piece enters the printer exclusion area: {pieces[i][0]}")
        for j in range(i):
            if np.all(high >= lows[j]) and np.all(highs[j] >= low) and outline(i).intersects(outline(j)):
                raise ValueError(f"Overlapping print footprints: {pieces[i][0]} and {pieces[j][0]}")
    return lows + shift


def print_setup(template, volumes):
    with ZipFile(template) as archive:
        settings = json.loads(archive.read("Metadata/project_settings.config"))
    slots = sorted({piece["filament"] for volume in volumes for row in volume["plates"]
                    for piece in row["objects"]})
    filaments = [dict(slot=i, material=settings["filament_type"][i-1],
                      preset=settings["filament_settings_id"][i-1],
                      colour=settings["filament_colour"][i-1]) for i in slots]
    print_settings = dict(
        process=settings["print_settings_id"], build_plate=settings["curr_bed_type"],
        layer_height_mm=float(settings["layer_height"]), wall_loops=int(settings["wall_loops"]),
        infill_density=settings["sparse_infill_density"], infill_pattern=settings["sparse_infill_pattern"],
        supports_enabled=str(settings["enable_support"]) == "1",
    )
    if print_settings["supports_enabled"] and settings.get("support_type"):
        print_settings["support_type"] = settings["support_type"]
    return dict(printer=settings["printer_model"], nozzle_diameter_mm=float(settings["nozzle_diameter"][0]),
                filaments=filaments, print_settings=print_settings)


def makerworld_listing(root, setup, title, volumes):
    source = root / "working_makerworld.yaml"
    listing = dict(design_type="Original")
    if source.is_file():
        fields = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
        listing.update({key: value for key, value in fields.items() if value is not None and value != ""})
    listing["model_name"] = title
    listing.update(setup)
    listing["material"] = ", ".join(dict.fromkeys(f["material"] for f in setup["filaments"]))
    settings = setup["print_settings"]
    listing["print_profiles"] = []
    for volume in volumes:
        rows = volume["plates"]
        first, last = rows[0]["catalogue_plate"], rows[-1]["catalogue_plate"]
        span = str(first) if first == last else f"{first}–{last}"
        listing["print_profiles"].append(dict(
            file=volume["file"], name=f"{title} · {span}",
            description=f"Catalogue plate{'s' if len(rows) > 1 else ''} {span}. "
                        f"{listing['material']}, {settings['layer_height_mm']:g} mm layers, "
                        f"{settings['wall_loops']} walls and {settings['infill_density']} "
                        f"{settings['infill_pattern']} infill.",
        ))
    return listing


def write_summary(*, plates, template, output, title):
    """Each piece is a (name, oriented single-body trimesh in millimetres) pair."""
    plates = [p if isinstance(p, SummaryPlate) else SummaryPlate("", p[0], p[1], [], "") for p in plates]
    names = [p.name for p in plates]
    if not names or len(set(names)) != len(names):
        raise ValueError("Expected distinct, nonempty plate inventory")
    with ZipFile(template) as source:
        profile = source.read("Metadata/project_settings.config")
    printer = json.loads(profile)
    corners = xy(printer["printable_area"])
    bed = corners.max(axis=0)
    if set(map(tuple, corners)) != {(0, 0), (bed[0], 0), (0, bed[1]), tuple(bed)}:
        raise ValueError("Expected an axis-aligned rectangular bed starting at (0, 0)")
    excluded = [(p.min(axis=0), p.max(axis=0)) for p in xy(printer.get("bed_exclude_area", [])).reshape(-1, 4, 2)]
    height = float(printer["printable_height"])
    columns = math.ceil(math.sqrt(len(plates)))
    model = ET.Element(core("model"), unit="millimeter", attrib={"xml:lang": "en-US", "xmlns:BambuStudio": "http://schemas.bambulab.com/package/2021"})
    for key, value in [("Application", "BambuStudio-02.07.01.57"), ("BambuStudio:3mfVersion", "1"), ("Title", title)]:
        ET.SubElement(model, core("metadata"), name=key).text = value
    resources = ET.SubElement(model, core("resources"))
    build = ET.SubElement(model, core("build"))
    config = ET.Element("config")
    serial = 0
    expected_geometry = {}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        archive = Path(tmp) / "working.3mf"
        with ZipFile(archive, "w", ZIP_DEFLATED) as destination:
            destination.writestr(member("[Content_Types].xml"), '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="application/octet-stream"/><Default Extension="png" ContentType="image/png"/></Types>')
            destination.writestr(member("_rels/.rels"), '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="model" Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/><Relationship Id="thumb" Target="/Metadata/plate_1.png" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/></Relationships>')
            destination.writestr(member("Metadata/project_settings.config"), profile)
            for i, spec in enumerate(plates):
                name, pieces = spec.name, spec.pieces
                if not pieces:
                    raise ValueError(f"Empty plate: {name}")
                plate = ET.SubElement(config, "plate")
                thumbnail = f"Metadata/plate_{i + 1}.png"
                for key, value in [("plater_id", str(i + 1)), ("plater_name", name), ("locked", "false"), ("thumbnail_file", thumbnail)]:
                    ET.SubElement(plate, "metadata", key=key, value=value)
                image = Image.new("RGB", (400, 400), "#f1f1ed")
                draw = ImageDraw.Draw(image)
                origin = bed * 1.2 * np.array([i % columns, -(i // columns)])
                layout = production_layout if spec.keep_layout else arrange
                for (label, mesh), low, slot in zip(pieces, layout(pieces, bed, excluded, height), spec.slots(), strict=True):
                    if not 1 <= slot <= len(printer["filament_colour"]):
                        raise ValueError(f"Unknown filament {slot} for {label}")
                    if not mesh.is_volume or mesh.body_count != 1:
                        raise ValueError(f"Expected closed production mesh: {label}")
                    mesh = mesh.copy()
                    mesh.apply_translation(-mesh.bounds[0])
                    serial += 1
                    x, y = origin + low
                    transform = f"1 0 0 0 1 0 0 0 1 {x:.8f} {y:.8f} 0"
                    add_printable_copy(serial=serial, name=label, mesh=geometry(mesh), resources=resources,
                                       build=build, settings=config, plate=plate, filament=slot,
                                       transform=transform)
                    expected_geometry[str(2*serial)] = mesh.extents, transform
                    points = (mesh.triangles[mesh.face_normals[:, 2] > 0.001, :, :2] + low) * (400 / bed)
                    points[:, :, 1] = 400 - points[:, :, 1]
                    for triangle in points:
                        draw.polygon(triangle.flatten().tolist(), fill=printer["filament_colour"][slot-1][:7])
                buffer = io.BytesIO()
                image.save(buffer, "PNG")
                destination.writestr(member(thumbnail), buffer.getvalue())
            with destination.open(member("3D/3dmodel.model"), "w") as stream:
                ET.ElementTree(model).write(stream, encoding="utf-8", xml_declaration=True)
            destination.writestr(member("Metadata/model_settings.config"), ET.tostring(config, encoding="utf-8"))
        resources.clear()
        checked = validate_kit_archive(archive, count=serial)
        for oid, geom in checked.items():
            coords = np.array([[float(v.get(axis)) for axis in "xyz"] for v in geom.find(core("vertices"))])
            extent, _ = expected_geometry[oid]
            if not np.allclose(coords.min(axis=0), 0, atol=1e-6) or not np.allclose(np.ptp(coords, axis=0), extent, rtol=0, atol=1e-6):
                raise ValueError(f"Serialized mesh dimensions or origin changed for object {oid}")
        checked.clear()
        with ZipFile(archive) as z:
            if z.testzip() is not None or z.read("Metadata/project_settings.config") != profile:
                raise ValueError("Archive CRC mismatch")
            actual = ET.fromstring(z.read("Metadata/model_settings.config"))
            with z.open("3D/3dmodel.model") as xml_stream:
                for _, item in ET.iterparse(xml_stream, events=("end",)):
                    if item.tag == core("item") and item.get("transform") != expected_geometry[item.get("objectid")][1]:
                        raise ValueError("Serialized plate transform differs from the production layout")
                    item.clear()
            inventory = [(p.find("metadata[@key='plater_name']").get("value"), len(p.findall("model_instance"))) for p in actual.findall("plate")]
            if inventory != [(spec.name, len(spec.pieces)) for spec in plates]:
                raise ValueError("Plate inventory differs from source")
            objects = {o.get("id"): (o.find("metadata[@key='name']").get("value"),
                                      int(o.find("metadata[@key='extruder']").get("value")))
                       for o in actual.findall("object")}
            for plate_node, spec in zip(actual.findall("plate"), plates, strict=True):
                saved = [objects[n.get("value")] for n in plate_node.findall("model_instance/metadata[@key='object_id']")]
                if saved != [(piece[0], slot) for piece, slot in zip(spec.pieces, spec.slots(), strict=True)]:
                    raise ValueError(f"Saved object names or filament assignments differ on {spec.name}")
        archive.replace(output)
    print(f"{output}: {len(plates)} plates, {serial} editable pieces", flush=True)


def publish_summary(*, plates, template, title, repo_root, folder=None, include_listing=True):
    """Write numbered nine-plate projects and their source inventory."""
    root = Path(repo_root).resolve()
    folder = root / "output/main" if folder is None else Path(folder)
    if not plates or len({p.name for p in plates}) != len(plates):
        raise ValueError("Supply a nonempty catalogue with unique plate names")
    folder.mkdir(parents=True, exist_ok=True)
    volumes = []
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp)
        for start in range(0, len(plates), PLATES_PER_FILE):
            number = len(volumes) + 1
            filename = "working.3mf" if number == 1 else f"working_{number}.3mf"
            batch = plates[start:start + PLATES_PER_FILE]
            rows = []
            for local, plate in enumerate(batch, 1):
                paths = []
                for source in plate.source_stls:
                    stl = (root / source).resolve()
                    if not stl.is_file() or stl.suffix.lower() != ".stl":
                        raise ValueError(f"Missing source STL for {plate.name}: {source}")
                    paths.append(stl.relative_to(root).as_posix())
                if not paths:
                    raise ValueError(f"No source STLs for {plate.name}")
                rows.append(dict(plate=local, catalogue_plate=start + local,
                                 part_id=plate.part_id, name=plate.name, source_stls=paths,
                                 source_sha256=[hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths],
                                 objects=[dict(name=name, filament=slot) for (name, _), slot
                                          in zip(plate.pieces, plate.slots(), strict=True)],
                                 printed_pieces=len(plate.pieces), notes=plate.notes))
            write_summary(plates=batch, template=template,
                          title=f"{title} ({number} of {math.ceil(len(plates) / PLATES_PER_FILE)})",
                          output=stage / filename)
            volumes.append(dict(file=filename, sha256=hashlib.sha256((stage/filename).read_bytes()).hexdigest(), plates=rows))
        index = dict(project=title, source_paths_relative_to="repository root",
                     max_plates_per_file=PLATES_PER_FILE, total_plates=len(plates), files=volumes)
        setup = print_setup(template, volumes)
        if include_listing:
            index["makerworld"] = makerworld_listing(root, setup, title, volumes)
        else:
            index["print_setup"] = setup
        index_file = stage / "plates.yaml"
        index_file.write_text(yaml.safe_dump(index, sort_keys=False, allow_unicode=True), encoding="utf-8")
        if folder.resolve() == root / "output/main":
            from print_project_readmes import catalogue_readme

            readme = folder / "README.md"
            existing = readme.read_text(encoding="utf-8") if readme.is_file() else ""
            rendered = stage / readme.name
            rendered.write_text(catalogue_readme(index, folder=folder, repo_root=root, existing=existing),
                                encoding="utf-8", newline="\n")
            rendered.replace(readme)
        expected = {volume["file"] for volume in volumes}
        for name in sorted(expected):
            (stage / name).replace(folder / name)
        index_file.replace(folder / index_file.name)
        for old in folder.glob("*.3mf"):
            if old.name not in expected and re.fullmatch(r"working_[1-9]\d*\.3mf|plates_\d+-\d+\.3mf", old.name):
                old.unlink()
