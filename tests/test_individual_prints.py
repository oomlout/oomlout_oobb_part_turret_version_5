"""Verify the editable child files with the production Manifold export pipeline."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import trimesh

from turret_cad import export_mesh
from working_oomp_populate import catalogue_records
from working_printed_pieces import digest


class IndividualPrintTests(unittest.TestCase):
    def test_standalone_cad_matches_each_production_body(self):
        checked = {}
        executable = shutil.which("openscad.com") or shutil.which("openscad")
        self.assertIsNotNone(executable)
        with TemporaryDirectory() as temp:
            stage = Path(temp)
            for record in catalogue_records():
                paths = sorted(record.parent.glob("part_*/3dpr.scad"))
                self.assertEqual(len(paths), 10)
                for path in paths:
                    with self.subTest(turret=record.parent.name, piece=path.parent.name):
                        key = digest(path)
                        if key not in checked:
                            shutil.copyfile(path, stage / "3dpr.scad")
                            export_mesh(executable=executable, staging=stage, name="3dpr")
                            checked[key] = trimesh.load_mesh(stage / "3dpr.stl")
                        mesh = checked[key]
                        source = trimesh.load_mesh(path.with_suffix(".stl"))
                        self.assertTrue(source.is_volume and mesh.is_volume)
                        np.testing.assert_allclose(mesh.bounds, source.bounds, atol=.001)
                        np.testing.assert_allclose(mesh.volume, source.volume, rtol=2e-6, atol=.02)
                        np.testing.assert_allclose(mesh.center_mass, source.center_mass, atol=.0005)
                        self.assertEqual(mesh.euler_number, source.euler_number)
