import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from bureaucrat.config import Config
from bureaucrat.environment import Environment
from bureaucrat.cli import parse_options


class EnvironmentAndCliTests(unittest.TestCase):
    def test_root_option_accepts_english_flag(self):
        with patch.object(sys, "argv", ["bureaucrat", "--root", "custom-root"]):
            self.assertEqual(parse_options().root, Path("custom-root"))

    def test_explicit_relative_root_is_resolved_from_current_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            working_directory = Path(temporary_directory)
            root = working_directory / "custom-root"
            (root / "Formulars").mkdir(parents=True)
            (root / "Archive").mkdir()
            (root / "Inbox").mkdir()
            previous_directory = Path.cwd()
            try:
                os.chdir(working_directory)
                environment = Environment(SimpleNamespace(root=Path("custom-root")))
            finally:
                os.chdir(previous_directory)

        self.assertEqual(environment.root, root.resolve())
        self.assertEqual(environment.formulars, root.resolve() / "Formulars")
        self.assertEqual(environment.archive, root.resolve() / "Archive")
        self.assertEqual(environment.inbox, root.resolve() / "Inbox")

    def test_omitted_root_uses_current_directory_for_installed_package(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            working_directory = Path(temporary_directory)
            (working_directory / "Formulars").mkdir()
            (working_directory / "Archive").mkdir()
            previous_directory = Path.cwd()
            try:
                os.chdir(working_directory)
                environment = Environment(SimpleNamespace(root=None))
                self.assertTrue(
                    os.path.samefile(environment.root, working_directory)
                )
                self.assertTrue(
                    os.path.samefile(
                        environment.formulars,
                        working_directory / "Formulars",
                    )
                )
                self.assertTrue(
                    os.path.samefile(
                        environment.archive,
                        working_directory / "Archive",
                    )
                )
                self.assertFalse(environment.inbox.exists())
            finally:
                os.chdir(previous_directory)

    def test_explicit_root_does_not_require_inbox(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "Formulars").mkdir()
            (root / "Archive").mkdir()

            environment = Environment(SimpleNamespace(root=root))

            self.assertEqual(environment.root, root.resolve())
            self.assertFalse(environment.inbox.exists())

    def test_omitted_root_is_inferred_from_inbox_subdirectory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workspace = Path(temporary_directory)
            (workspace / "Archive").mkdir()
            (workspace / "Formulars").mkdir()
            inbox = workspace / "Inbox"
            process = inbox / "VSH"
            process.mkdir(parents=True)
            previous_directory = Path.cwd()
            try:
                os.chdir(process)
                environment = Environment(SimpleNamespace(root=None))
            finally:
                os.chdir(previous_directory)

            self.assertTrue(
                os.path.samefile(environment.root, workspace)
            )
            self.assertTrue(
                os.path.samefile(environment.inbox, inbox)
            )
            self.assertEqual(environment.current_user, "")

    def test_current_user_is_first_directory_below_archive(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workspace = Path(temporary_directory)
            archive = workspace / "Archive"
            (workspace / "Formulars").mkdir()
            process = archive / "VSH" / "AGT_MAG"
            process.mkdir(parents=True)
            (workspace / "Inbox").mkdir()
            previous_directory = Path.cwd()
            try:
                os.chdir(process)
                environment = Environment(SimpleNamespace(root=None))
            finally:
                os.chdir(previous_directory)

            self.assertEqual(environment.current_user, "VSH")

    def test_omitted_root_preserves_frozen_executable_directory_strategy(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            executable = root / "bureaucrat.exe"
            (root / "Formulars").mkdir()
            (root / "Archive").mkdir()
            (root / "Inbox").mkdir()
            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "executable", str(executable)
            ):
                environment = Environment(SimpleNamespace(root=None))

        self.assertEqual(environment.root, root)

    def test_config_reports_selected_root(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest = root / "manifest.yaml"
            manifest.touch()
            config = Config(
                SimpleNamespace(
                    manifest=manifest,
                    root=root,
                    command="check",
                    debug=False,
                    dry_run=False,
                )
            )

        self.assertIn(str(root), str(config))


if __name__ == "__main__":
    unittest.main()
