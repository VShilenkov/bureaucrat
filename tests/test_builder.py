import tempfile
import unittest
from pathlib import Path

from bureaucrat.builder import PackageBuilder, parse_args


class PackageBuilderTests(unittest.TestCase):
    def test_parse_build_and_install_modes(self):
        _, build_options = parse_args(["build"])
        _, install_options = parse_args(["install"])
        _, dev_options = parse_args(["install", "dev"])
        _, dev_flag_options = parse_args(["install", "--dev"])
        _, test_options = parse_args(["test"])
        _, test_pattern_options = parse_args(["test", "-p", "test_builder.py"])

        self.assertEqual(build_options.command, "build")
        self.assertEqual(install_options.command, "install")
        self.assertFalse(install_options.dev)
        self.assertTrue(dev_options.mode == "dev")
        self.assertTrue(dev_flag_options.dev)
        self.assertEqual(test_options.command, "test")
        self.assertEqual(test_options.pattern, "test*.py")
        self.assertEqual(test_pattern_options.pattern, "test_builder.py")

    def test_clean_removes_build_artifacts_without_removing_venv(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = Path(temporary_directory)
            (repository / "dist").mkdir()
            (repository / "build").mkdir()
            (repository / "bureaucrat.egg-info").mkdir()
            (repository / "__pycache__").mkdir()
            (repository / ".venv").mkdir()

            PackageBuilder(repository=repository).clean()

            self.assertFalse((repository / "dist").exists())
            self.assertFalse((repository / "build").exists())
            self.assertFalse((repository / "bureaucrat.egg-info").exists())
            self.assertFalse((repository / "__pycache__").exists())
            self.assertTrue((repository / ".venv").exists())

    def test_clean_with_venv_removes_development_environment(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = Path(temporary_directory)
            (repository / ".venv").mkdir()

            PackageBuilder(repository=repository).clean(include_venv=True)

            self.assertFalse((repository / ".venv").exists())


if __name__ == "__main__":
    unittest.main()
