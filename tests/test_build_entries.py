"""Exercise build entry points without running CAD, population or project actions."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
BACKENDS = (
    "working_oomp_populate", "working_oomp", "working_scad",
    "working_svg", "working_action", "working_solidcraft", "working_3mf",
)


def load(filename):
    spec = importlib.util.spec_from_file_location("entry_test_" + filename, PROJECT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_entry(filename, **kwargs):
    calls = []
    def record(name):
        return SimpleNamespace(main=lambda **options: calls.append((name, options)))
    modules = {name: record(name) for name in BACKENDS}
    modules["turret_assembly"] = record("turret_assembly")
    modules["working"] = load("working.py")
    with patch.dict(sys.modules, modules):
        load(filename).main(**kwargs)
    return calls


class BuildEntryTests(unittest.TestCase):
    def test_make_all_publishes_turret_assembly_after_print_projects(self):
        calls = run_entry("action_make_all.py", slice_profiles=True, filter="9_width")
        self.assertEqual([name for name, _ in calls], [
            "working_oomp_populate", "working_oomp", "working_svg", "working_scad",
            "working_3mf", "turret_assembly",
        ])
        self.assertEqual(calls[3][1]["typ"], "all")
        self.assertEqual(calls[-2][1], {
            "filter": "9_width", "slice_profiles": True, "publish_readme": False})
        self.assertEqual(calls[-1][1]["filter"], "9_width")

    def test_make_all_uses_scad_recipe_source_when_selected(self):
        calls = run_entry("action_make_all.py", run_solidcraft="working_scad")
        self.assertEqual([name for name, _ in calls], [
            "working_oomp_populate", "working_oomp", "working_svg", "working_scad",
            "working_solidcraft", "working_3mf", "turret_assembly",
        ])
        self.assertTrue(calls[1][1]["wait_for_completion"])
        self.assertEqual(dict(calls)["working_solidcraft"], {"solidcraft_context": {
            "recipe_source": "working_scad", "export_extras": True,
            "export_stl": True, "verify_solidcraft": False}})
        self.assertTrue(all("recipe_source" not in options for _, options in calls[:-1]))

    def test_release_validates_print_projects_before_publishing_assembly(self):
        calls = run_entry("working.py", slice_profiles=True, filter="9_width")
        self.assertEqual(calls[-2], ("working_3mf", {
            "filter": "9_width", "slice_profiles": True, "publish_readme": False}))
        self.assertEqual(calls[-1][0], "turret_assembly")

    def test_solidcraft_only_honors_scad_source_and_explicit_disable(self):
        calls = run_entry("action_make_solidcraft.py", run_solidcraft="working_scad")
        self.assertEqual(calls[-1][1]["solidcraft_context"]["recipe_source"], "working_scad")
        calls = run_entry("action_make_solidcraft.py", run_solidcraft=False)
        self.assertNotIn("working_solidcraft", [name for name, _ in calls])

    def test_explicit_true_keeps_independent_native_recipes_in_both_actions(self):
        for filename in ("action_make_all.py", "action_make_solidcraft.py"):
            with self.subTest(filename=filename):
                calls = run_entry(filename, run_solidcraft=True)
                self.assertNotIn("recipe_source", dict(calls)["working_solidcraft"]["solidcraft_context"])
                self.assertTrue(dict(calls)["working_solidcraft"]["solidcraft_context"]["export_stl"])

    def test_invalid_solidcraft_mode_fails_before_actions_run(self):
        with self.assertRaisesRegex(ValueError, "run_solidcraft"):
            run_entry("action_make_all.py", run_solidcraft="false")

    def test_make_all_preserves_explicit_native_opt_out(self):
        calls = run_entry("action_make_all.py", run_solidcraft=False)
        self.assertNotIn("working_solidcraft", [name for name, _ in calls])

    def test_make_all_preserves_explicit_export_opt_out(self):
        calls = run_entry("action_make_all.py", run_solidcraft="working_scad", export_extras=False, export_stl=False)
        self.assertEqual(dict(calls)["working_solidcraft"], {"solidcraft_context": {
            "recipe_source": "working_scad", "export_extras": False, "export_stl": False, "verify_solidcraft": False}})

    def test_solidcraft_action_requests_step_png_and_stl_by_default(self):
        calls = run_entry("action_make_solidcraft.py")
        self.assertEqual(calls[-1], ("working_solidcraft", {"solidcraft_context": {
            "recipe_source": "working_scad", "export_extras": True, "export_stl": True, "verify_solidcraft": False}}))

    def test_native_only_routes_context_and_disables_other_outputs(self):
        context = {"modes": ["true"], "part_filter": "pilot"}
        calls = run_entry(
            "action_make_solidcraft.py", solidcraft_context=context,
            run_scad=True, run_svg=True, run_action=True, run_solidcraft=True,
            export_extras=False, export_stl=False, verify_solidcraft=True,
        )
        self.assertEqual([name for name, _ in calls], [
            "working_oomp_populate", "working_oomp", "working_solidcraft",
        ])
        self.assertTrue(calls[1][1]["wait_for_completion"])
        self.assertEqual(calls[-1][1], {"solidcraft_context": {**context, "export_extras": False, "export_stl": False, "verify_solidcraft": True}})
        self.assertEqual(context, {"modes": ["true"], "part_filter": "pilot"})
        for _, options in calls[:-1]:
            self.assertNotIn("export_extras", options)
            self.assertNotIn("export_stl", options)
            self.assertNotIn("verify_solidcraft", options)

    def test_missing_export_flags_default_to_native_only(self):
        calls = []
        native = SimpleNamespace(main=lambda **options: calls.append(options))
        with patch.dict(sys.modules, {"working_solidcraft": native}):
            load("working.py").run(run_solidcraft=True)
        self.assertEqual(calls, [{"solidcraft_context": {"export_extras": False, "export_stl": False, "verify_solidcraft": False}}])

    def test_scad_scripts_exclude_native_even_with_inherited_flag(self):
        for filename in ("action_make_scad.py", "action_make_scad_no_stl.py"):
            with self.subTest(filename=filename):
                calls = run_entry(filename, run_solidcraft=True)
                self.assertEqual([name for name, _ in calls], [
                    "working_oomp_populate", "working_oomp", "working_scad",
                ])
