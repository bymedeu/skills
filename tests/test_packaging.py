import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_dist", ROOT / "scripts/build_dist.py"
)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class PluginArchiveTests(unittest.TestCase):
    def test_plugin_upload_layout_and_manifest_agreement(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.plugin_archive(output)
            with zipfile.ZipFile(output / "skills-plugin.zip") as archive:
                self.assertIsNone(archive.testzip())
                portable = json.loads(archive.read("plugin.json"))
                compatibility = json.loads(archive.read(".codex-plugin/plugin.json"))
                self.assertEqual(portable["name"], compatibility["name"])
                self.assertEqual(portable["version"], compatibility["version"])
                self.assertEqual(compatibility["skills"], "./skills/")
                for name in build.NAMES:
                    self.assertIn(f"skills/{name}/SKILL.md", archive.namelist())
                    script = (
                        "check_limits.py"
                        if name == "check-limits"
                        else "usage_guard.py"
                    )
                    self.assertIn(f"skills/{name}/scripts/{script}", archive.namelist())
                self.assertNotIn("SKILL.md", archive.namelist())
                self.assertFalse(
                    any("__pycache__" in name for name in archive.namelist())
                )

    def test_check_limits_upload_contains_only_requested_skill(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build.plugin_archive(
                output, ("check-limits",), "check-limits", "check-limits-plugin.zip"
            )
            with zipfile.ZipFile(output / "check-limits-plugin.zip") as archive:
                skills = [
                    name for name in archive.namelist() if name.endswith("/SKILL.md")
                ]
                self.assertEqual(skills, ["skills/check-limits/SKILL.md"])
                for name in ("plugin.json", ".codex-plugin/plugin.json"):
                    manifest = json.loads(archive.read(name))
                    self.assertEqual(manifest["name"], "check-limits")
                    interface = (
                        manifest.get("interface")
                        or manifest["extensions"]["com.openai"]["interface"]
                    )
                    self.assertLessEqual(len(interface["shortDescription"]), 30)


if __name__ == "__main__":
    unittest.main()
