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
                    self.assertIn(
                        f"skills/{name}/scripts/usage_guard.py", archive.namelist()
                    )
                self.assertNotIn("SKILL.md", archive.namelist())
                self.assertFalse(
                    any("__pycache__" in name for name in archive.namelist())
                )


if __name__ == "__main__":
    unittest.main()
