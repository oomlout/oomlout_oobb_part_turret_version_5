"""Cross-check a turret kit from definitions through plate, step and viewer links."""
from collections import Counter
import csv
import json
import re
import unittest
from urllib.parse import urlsplit, unquote

import fitz
import yaml

from turret_assembly import ROOT, file_hash
from working_oomp_populate import build_oomp_id, get_active_parts
from working_printed_pieces import digest, links


class TurretPublicationTests(unittest.TestCase):
    def test_published_inventory(self):
        records = get_active_parts()
        self.assertEqual([record["oobb_details"]["width"] for record in records], [11, 9, 7])
        for record in records:
            ident = build_oomp_id(record)
            with self.subTest(design=ident):
                folder = ROOT / "parts" / ident
                source = yaml.safe_load((ROOT / "parts_source" / ident / "working.yaml").read_bytes())
                resolved = yaml.safe_load((folder / "working.yaml").read_bytes())
                for key, value in record.items():
                    self.assertEqual(source[key], value)
                    self.assertEqual(resolved[key], value)
                output = folder / "assembly"
                manifest = json.loads((output / "assembly_manifest.json").read_bytes())
                for filename, sha in manifest["source_hashes"].items():
                    self.assertEqual(sha, file_hash(ROOT / filename), filename)
                for image, sha in manifest["illustrations"].items():
                    self.assertEqual(sha, digest(output / "render/raw" / image))
                parts = manifest["parts"]
                self.assertEqual(manifest["physical_item_count"], 78)
                self.assertEqual(parts["bearing"]["quantity"], 12)
                self.assertEqual(parts["washer"]["quantity"], 16)
                self.assertEqual(parts["face_bolt"]["quantity"], 8)
                self.assertEqual(parts["joint_bolt"]["quantity"], 4)
                self.assertEqual(parts["nut"]["quantity"], 12)
                self.assertEqual(parts["joining_screw"]["quantity"], 8)
                self.assertEqual(parts["joining_nut"]["quantity"], 8)
                self.assertEqual(manifest["steps"][2]["loose_parts"], dict(bearing=8, washer=8, face_bolt=8))
                self.assertEqual(manifest["steps"][5]["loose_parts"], dict(bearing=4, washer=8))
                pieces = json.loads((folder / "pieces.json").read_bytes())
                self.assertEqual([r["role"] for r in pieces], ["frame", "rotor"] + ["upper"]*4 + ["lower"]*4)
                with (output / "parts.csv").open(encoding="utf-8", newline="") as stream:
                    counts = {r["id"]: int(r["quantity"]) for r in csv.DictReader(stream)}
                self.assertEqual(sum(counts.values()), 78)
                readme = (folder / "README.md").read_text(encoding="utf-8")
                with fitz.open(output / "assembly_instructions.pdf") as book:
                    self.assertEqual(len(book), 8)
                    for row in pieces:
                        n = row["index"]
                        leaf = folder / row["folder"]
                        self.assertEqual(row["links"], links(resolved, n))
                        self.assertEqual(digest(leaf / "3dpr.stl"), row["stl_sha256"])
                        self.assertEqual(yaml.safe_load((leaf / "piece.yaml").read_bytes()), row)
                        self.assertEqual(row["source_sha256"], digest(folder / "3dpr.stl"))
                        self.assertEqual(counts[ident + "/" + leaf.name], 1)
                        self.assertEqual(readme.count(f"[P{n}](part_{n}/)"), 2)
                        target = manifest["book"]["holder_url"] + "/" + leaf.name
                        for page in (book[2], book[4 if n <= 2 else 3]):
                            self.assertEqual(sum(link.get("uri") == target for link in page.get_links()), 1)
                        self.assertIn(row["links"]["a"].split("/")[-1], book[2].get_text())

    def test_print_projects(self):
        expected = {build_oomp_id(record) for record in get_active_parts()}
        for folder in [ROOT / "output/main"] + [ROOT / "parts" / ident for ident in expected]:
            index = yaml.safe_load((folder / "plates.yaml").read_bytes())
            project, = index["files"]
            report, = index["slice_validation"]
            self.assertEqual(digest(folder / project["file"]), project["sha256"])
            self.assertEqual(report["sha256"], project["sha256"])
            self.assertEqual({p["part_id"] for p in project["plates"]},
                             expected if folder.name == "main" else {folder.name})
            for plate, sliced in zip(project["plates"], report["plates"], strict=True):
                ident = plate["part_id"]
                source = ROOT / "parts" / ident
                self.assertEqual(plate["source_sha256"], [digest(source / "3dpr.stl")])
                rows = json.loads((source / "pieces.json").read_bytes())
                self.assertEqual(Counter(p["name"] for p in plate["objects"]), Counter(row["name"] for row in rows))
                self.assertEqual([p["name"] for p in plate["objects"] if p["filament"] == 1], ["Rotating disc"])
                self.assertEqual(sliced["plate"], plate["plate"])
                self.assertEqual(sliced["objects"], 10)
                self.assertFalse(sliced["warnings"])
                self.assertGreater(sliced["gcode_bytes"], 0)

    def test_local_links_and_navigation(self):
        for marker in (ROOT / "navigation_oobb").rglob("oomp_id.txt"):
            ident = marker.read_text().strip()
            self.assertEqual(digest(marker.with_name("3dpr.stl")), digest(ROOT / "parts" / ident / "3dpr.stl"))
        for directory in (ROOT, ROOT / "parts", ROOT / "navigation_oobb", ROOT / "output/main", ROOT / "presentation"):
            paths = directory.glob("README*.md") if directory == ROOT else directory.rglob("README*.md")
            for path in paths:
                text = path.read_text(encoding="utf-8")
                for link in re.findall(r'(?:\]\(|(?:src|href)=")([^)"]+)', text):
                    url = urlsplit(link)
                    if not url.scheme and url.path:
                        self.assertTrue((path.parent / unquote(url.path)).exists(), f"{path} -> {link}")
