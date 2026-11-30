"""Run with: python -m unittest discover -s Tools -p 'test_*.py'."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("check_godot_source.py")


class SourceHandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def check(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root)],
            capture_output=True, text=True, check=False,
        )

    def write_project(self, scene: str = "res://Scenes/Main.tscn") -> None:
        (self.root / "project.godot").write_text(
            '[application]\nrun/main_scene="' + scene + '"\n', encoding="utf-8"
        )

    def test_missing_source_fails(self) -> None:
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("project.godot is missing", result.stdout)
        self.assertIn("no tracked Godot", result.stdout)

    def test_tracked_main_scene_passes(self) -> None:
        self.write_project()
        scene = self.root / "Scenes" / "Main.tscn"
        scene.parent.mkdir(parents=True)
        scene.write_text("[gd_scene format=3]\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "project.godot", "Scenes/Main.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("configured main scene is tracked", result.stdout)

    def test_tracked_unicode_main_scene_passes(self) -> None:
        self.write_project("res://Scenes/Balık.tscn")
        scene = self.root / "Scenes" / "Balık.tscn"
        scene.parent.mkdir(parents=True)
        scene.write_text("[gd_scene format=3]\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "config", "core.quotePath", "true"], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "project.godot", "Scenes/Balık.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("configured main scene is tracked", result.stdout)

    def test_missing_configured_scene_fails(self) -> None:
        self.write_project("res://Scenes/Other.tscn")
        scene = self.root / "Scenes" / "Main.tscn"
        scene.parent.mkdir(parents=True)
        scene.write_text("[gd_scene format=3]\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "project.godot", "Scenes/Main.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("configured main scene is missing or untracked", result.stdout)

    def test_empty_tracked_scene_fails(self) -> None:
        self.write_project()
        scene = self.root / "Scenes" / "Main.tscn"
        scene.parent.mkdir(parents=True)
        scene.touch()
        subprocess.run(["git", "-C", str(self.root), "add", "project.godot", "Scenes/Main.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("configured main scene is missing or untracked", result.stdout)

    def test_symlinked_main_scene_fails(self) -> None:
        self.write_project()
        scene = self.root / "Scenes" / "Main.tscn"
        scene.parent.mkdir(parents=True)
        target = self.root / "actual.tscn"
        target.write_text("[gd_scene format=3]\n", encoding="utf-8")
        try:
            scene.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable")
        subprocess.run(["git", "-C", str(self.root), "add", "project.godot", "Scenes/Main.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("configured main scene is missing or untracked", result.stdout)

    def test_untracked_project_fails(self) -> None:
        self.write_project()
        scene = self.root / "Scenes" / "Main.tscn"
        scene.parent.mkdir(parents=True)
        scene.write_text("[gd_scene format=3]\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "Scenes/Main.tscn"], check=True)
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("not tracked by Git", result.stdout)


if __name__ == "__main__":
    unittest.main()
