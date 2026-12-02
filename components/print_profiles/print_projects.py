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


FORMAT = "oobb-print-projects-v1"
VOLUME = re.compile(r"working(?:_[2-9]|_[1-9]\d+)?\.3mf")


def part_folder(part_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", part_id):
        raise ValueError(f"Expected a single catalogue ID: {part_id!r}")
    return part_id + "_main"


def output_lock(output):
    key = hashlib.sha256(os.path.normcase(str(output.resolve())).encode()).hexdigest()
    return FileLock(str(Path(tempfile.gettempdir()) / f"oobb-3mf-{key}.lock"))


def file_hashes(index):
    return {v["file"]: v["sha256"] for v in index["files"]}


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
    if full_catalogue:
        sets["main"] = plates
    with output_lock(output), tempfile.TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        for name, records in sets.items():
            folder = stage / name
            heading = title if name == "main" else (records[0].name if len(records) == 1 else records[0].part_id)
            publish_summary(plates=records, template=template, folder=folder, title=heading, repo_root=root)
            index = folder / "plates.yaml"
            data = yaml.safe_load(index.read_bytes())
            data.update(format=FORMAT, scope="catalogue" if name == "main" else "part",
                        description=(description or title) if name == "main" else records[0].notes,
                        template=template.relative_to(root).as_posix(),
                        template_sha256=hashlib.sha256(template.read_bytes()).hexdigest())
            previous = output / name / "plates.yaml"
            if previous.is_file():
                old = yaml.safe_load(previous.read_bytes()) or {}
                if old.get("slice_validation") and file_hashes(old) == file_hashes(data):
                    data["slice_validation"] = old["slice_validation"]
            index.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

        # Touch only generated names. Retire a removed design only when its prior index
        # identifies it as ours. Keep unrelated files in each output folder.
        changed = []
        obsolete = []
        for name in sets:
            dest = output / name
            dest.mkdir(exist_ok=True)
            for src in sorted((stage/name).iterdir(), key=lambda p: p.name == "plates.yaml"):
                target = dest / src.name
                if not target.is_file() or not filecmp.cmp(src, target, shallow=False):
                    changed.append((target, src))
            obsolete.extend(p for p in dest.glob("working*.3mf")
                            if VOLUME.fullmatch(p.name) and not (stage/name/p.name).exists())
        if full_catalogue:
            for index in output.glob("*_main/plates.yaml"):
                if index.parent.name not in sets and (yaml.safe_load(index.read_bytes()) or {}).get("format") == FORMAT:
                    obsolete.extend(p for p in index.parent.iterdir() if VOLUME.fullmatch(p.name))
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
    return [output / name / "plates.yaml" for name in sets]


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
        with output_lock(index.parent.parent), tempfile.TemporaryDirectory(dir=index.parent) as tmp:
            current = yaml.safe_load(index.read_bytes())
            if file_hashes(current) != file_hashes(data):
                raise ValueError(f"Print projects changed during slicing: {index}")
            current["slice_validation"] = checks
            revised = Path(tmp) / "plates.yaml"
            revised.write_text(yaml.safe_dump(current, sort_keys=False, allow_unicode=True), encoding="utf-8")
            revised.replace(index)
