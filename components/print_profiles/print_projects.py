"""Publish the OOBB main and per-design print files, then optionally test them in Bambu Studio."""
from collections import Counter, defaultdict
import filecmp
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from filelock import FileLock
import yaml

from project_summary import publish_summary
from print_project_readmes import catalogue_readme


FORMAT = "oobb-print-projects-v1"
VOLUME = re.compile(r"working(?:_[2-9]|_[1-9]\d+)?\.3mf")


def part_folder(part_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", part_id):
        raise ValueError(f"Expected a single catalogue ID: {part_id!r}")
    return Path("parts") / part_id


def output_lock(output):
    key = hashlib.sha256(os.path.normcase(str(output.resolve())).encode()).hexdigest()
    return FileLock(str(Path(tempfile.gettempdir()) / f"oobb-3mf-{key}.lock"))


def file_hashes(index):
    return {v["file"]: v["sha256"] for v in index["files"]}


def owned_part_index(index, part_id):
    if not index.is_file():
        return {}
    data = yaml.safe_load(index.read_bytes()) or {}
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("scope") != "part":
        return {}
    files = data.get("files") or []
    if files and all(
        VOLUME.fullmatch(volume["file"]) and volume["plates"]
        and all(plate["part_id"] == part_id for plate in volume["plates"])
        for volume in files
    ):
        return data
    return {}


def publish_print_projects(*, plates, template, repo_root, title, description=None, full_catalogue=True):
    """Use stable populate order. A filtered build refreshes only the supplied part IDs."""
    root = Path(repo_root).resolve()
    template = Path(template).resolve()
    output = root / "output"
    output.mkdir(exist_ok=True)
    grouped = defaultdict(list)
    for plate in plates:
        grouped[part_folder(plate.part_id)].append(plate)
    if not grouped:
        raise ValueError("No printable designs supplied")
    sets = dict(grouped)
    main = Path("output/main")
    if full_catalogue:
        sets[main] = plates
    with output_lock(output), tempfile.TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        previous_parts = {}
        for name, records in sets.items():
            folder = stage / name
            catalogue = name == main
            heading = title if catalogue else (records[0].name if len(records) == 1 else records[0].part_id)
            publish_summary(plates=records, template=template, folder=folder, title=heading, repo_root=root,
                            include_listing=catalogue)
            index = folder / "plates.yaml"
            data = yaml.safe_load(index.read_bytes())
            data.update(format=FORMAT, scope="catalogue" if catalogue else "part",
                        template=template.relative_to(root).as_posix(),
                        template_sha256=hashlib.sha256(template.read_bytes()).hexdigest())
            if catalogue and description:
                data["description"] = description
            previous = root / name / "plates.yaml"
            if catalogue:
                old = (yaml.safe_load(previous.read_bytes()) or {}) if previous.is_file() else {}
            else:
                owned = owned_part_index(previous, name.name)
                if previous.exists() and not owned:
                    raise FileExistsError(f"Part print project already uses {previous}")
                previous_parts[name] = file_hashes(owned) if owned else {}
                legacy = output / (name.name + "_main") / "plates.yaml"
                old = owned or owned_part_index(legacy, name.name)
            if old.get("slice_validation") and file_hashes(old) == file_hashes(data):
                data["slice_validation"] = old["slice_validation"]
            index.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

        changed = []
        obsolete = []
        for name in sets:
            dest = root / name
            dest.mkdir(parents=True, exist_ok=True)
            if name == main:
                readme = dest / "README.md"
                existing = readme.read_text(encoding="utf-8") if readme.is_file() else ""
                catalogue_data = yaml.safe_load((stage / name / "plates.yaml").read_bytes())
                (stage / name / readme.name).write_text(
                    catalogue_readme(catalogue_data, folder=dest, repo_root=root, existing=existing),
                    encoding="utf-8", newline="\n",
                )
            for src in sorted((stage/name).iterdir(), key=lambda p: p.name == "plates.yaml"):
                target = dest / src.name
                if (name != main and VOLUME.fullmatch(target.name) and target.exists()
                        and target.name not in previous_parts[name]):
                    raise FileExistsError(f"Part print project already uses {target}")
                if not target.is_file() or not filecmp.cmp(src, target, shallow=False):
                    changed.append((target, src))
            if name == main:
                prior_volumes = [p.name for p in dest.glob("working*.3mf") if VOLUME.fullmatch(p.name)]
            else:
                prior_volumes = previous_parts[name]
            obsolete.extend(dest / filename for filename in prior_volumes
                            if not (stage / name / filename).exists())

        # Retire legacy and removed designs only when their index identifies
        # generated files. Leave other part files and legacy folder contents alone.
        for index in output.glob("*_main/plates.yaml"):
            identity = index.parent.name.removesuffix("_main")
            if full_catalogue or Path("parts") / identity in sets:
                old = owned_part_index(index, identity)
                if old:
                    obsolete.extend(index.parent / filename for filename in file_hashes(old))
                    obsolete.append(index)
        if full_catalogue:
            for index in (root / "parts").glob("*/plates.yaml"):
                if index.parent.relative_to(root) in sets:
                    continue
                old = owned_part_index(index, index.parent.name)
                if old:
                    obsolete.extend(index.parent / filename for filename in file_hashes(old))
                    obsolete.append(index)
        backups = []
        try:
            for target, src in changed + [(p, None) for p in obsolete]:
                prior = None
                if target.exists():
                    prior = stage / f"backup-{len(backups)}"
                    target.replace(prior)
                backups.append((target, prior))
                if src is not None:
                    src.replace(target)
        except BaseException:
            for target, prior in reversed(backups):
                if prior is None:
                    target.unlink(missing_ok=True)
                else:
                    prior.replace(target)
            raise
    return [root / name / "plates.yaml" for name in sets]


def slice_print_projects(indexes, *, executable=None):
    """Slice every listed file and compare Studio's per-plate objects with the saved project."""
    executable = (executable or os.environ.get("BAMBU_STUDIO_EXE") or shutil.which("bambu-studio")
                  or r"C:/Program Files/Bambu Studio/bambu-studio.exe")
    for index in indexes:
        index = Path(index)
        data = yaml.safe_load(index.read_bytes())
        checks = []
        for volume in data["files"]:
            project = index.parent / volume["file"]
            if hashlib.sha256(project.read_bytes()).hexdigest() != volume["sha256"]:
                raise ValueError(f"Index checksum differs from {project}")
            with ZipFile(project) as z:
                config = ET.fromstring(z.read("Metadata/model_settings.config"))
                object_names = {o.get("id"): o.find("metadata[@key='name']").get("value")
                                for o in config.findall("object")}
            saved = [Counter(object_names[item.get("value")] for item in
                             plate.findall("model_instance/metadata[@key='object_id']")) for plate in config.findall("plate")]
            with tempfile.TemporaryDirectory() as tmp:
                scratch = Path(tmp)
                log = scratch / "studio.log"
                with log.open("wb") as stream:
                    result = subprocess.run([str(executable), "--slice", "0", "--outputdir", tmp, str(project.resolve())],
                                            cwd=tmp, stdout=stream, stderr=subprocess.STDOUT)
                report_path = scratch / "result.json"
                if result.returncode or not report_path.is_file():
                    raise RuntimeError(f"Bambu Studio failed for {project}: {log.read_bytes()[-3000:].decode(errors='replace')}")
                report = json.loads(report_path.read_bytes())
                rows = sorted(report["sliced_plates"], key=lambda p: p["id"])
                ids = list(range(1, len(saved)+1))
                if report["return_code"] or [p["id"] for p in rows] != ids or len(saved) != len(volume["plates"]):
                    raise ValueError(f"Unexpected sliced plate count for {project}")
                for p, objects, row in zip(rows, saved, volume["plates"], strict=True):
                    gcode = scratch / f"plate_{p['id']}.gcode"
                    if (Counter(o["name"] for o in p["objects"]) != objects
                            or objects != Counter(o["name"] for o in row["objects"])
                            or not gcode.is_file() or not gcode.stat().st_size or p["warning_message"]):
                        raise ValueError(f"Inspect {project} plate {p['id']}: {p['warning_message']} / sliced objects {p['objects']}")
                with (scratch / "plate_1.gcode").open("rb") as stream:
                    version = re.search(rb"Bambu\s*Studio\s+([0-9.]+)", stream.read(8192), re.I)
                checks.append(dict(file=project.name, sha256=volume["sha256"],
                                   slicer="Bambu Studio" + (" " + version[1].decode() if version else ""),
                                   plates=[dict(plate=p["id"], objects=len(p["objects"]), filament_changes=p["filament_change_times"],
                                                filament_slots=[f["id"] for f in p["filaments"]],
                                                gcode_bytes=(scratch/f"plate_{p['id']}.gcode").stat().st_size,
                                                warnings=p["warning_message"]) for p in rows]))
            print(f"Sliced {project}: {len(rows)} plates, {sum(sum(r.values()) for r in saved)} objects, no plate warnings.", flush=True)
        with output_lock(index.parents[2] / "output"), tempfile.TemporaryDirectory(dir=index.parent) as tmp:
            current = yaml.safe_load(index.read_bytes())
            if file_hashes(current) != file_hashes(data):
                raise ValueError(f"Print projects changed during slicing: {index}")
            current["slice_validation"] = checks
            revised = Path(tmp) / "plates.yaml"
            revised.write_text(yaml.safe_dump(current, sort_keys=False, allow_unicode=True), encoding="utf-8")
            revised.replace(index)
