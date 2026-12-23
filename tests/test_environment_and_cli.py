import os
import sys
import tempfile
import unittest
import logging
import io
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from bureaucrat.config import Config
from bureaucrat.environment import Environment
from bureaucrat.cli import (
    deploy_manifest,
    find_manifest_files,
    parse_options,
    validate_manifest_directory,
)


class EnvironmentAndCliTests(unittest.TestCase):
    def test_version_option_prints_package_version(self):
        with patch.object(sys, "argv", ["bureaucrat", "--version"]):
            options = parse_options()
            self.assertTrue(options.version)

    def test_recursive_directory_option_is_parsed(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--directory", "processes", "-r"],
        ):
            options = parse_options()
            self.assertTrue(options.recursive)

        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml", "-r"],
        ):
            with self.assertRaises(SystemExit):
                parse_options()

    def test_debug_alias_is_normalized_to_log_level(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml", "--debug"],
        ):
            options = parse_options()
            self.assertFalse(hasattr(options, "debug"))
            self.assertEqual(options.log_level, "debug")

    def test_aliases_reject_explicit_conflicts(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml",
             "--debug", "--log-level", "trace"],
        ):
            with self.assertRaises(SystemExit):
                parse_options()

        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml",
             "--json", "--log-format", "text"],
        ):
            with self.assertRaises(SystemExit):
                parse_options()

    def test_help_shows_defaults_and_mode_restrictions(self):
        output = io.StringIO()
        with patch.object(sys, "argv", ["bureaucrat", "--help"]):
            with redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    parse_options()
        help_text = output.getvalue()
        self.assertIn("--manifest", help_text)
        self.assertIn("--directory", help_text)
        self.assertIn("--deploy", help_text)
        self.assertIn("--command", help_text)

    def test_document_commands_require_a_manifest_or_directory(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml", "--command", "check"],
        ):
            options = parse_options()
            self.assertEqual(options.command, "check")
            self.assertEqual(options.manifest, Path("manifest.yaml"))

        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--directory", "."],
        ):
            options = parse_options()
            self.assertEqual(options.directory, Path("."))

        with patch.object(sys, "argv", ["bureaucrat", "--directory", ".", "--command", "build"]):
            with self.assertRaises(SystemExit):
                parse_options()

    def test_json_and_log_file_options_are_parsed(self):
        with patch.object(
            sys,
            "argv",
            [
                "bureaucrat",
                "--json",
                "--manifest", "manifest.yaml",
                "--log-file",
                "bureaucrat.log",
            ],
        ):
            options = parse_options()
            self.assertFalse(hasattr(options, "json"))
            self.assertEqual(options.log_format, "json")
            self.assertEqual(options.log_file, Path("bureaucrat.log"))

    def test_logging_options_are_parsed_as_one_group(self):
        with patch.object(
            sys,
            "argv",
            [
                "bureaucrat",
                "--log-level",
                "warning",
                "--log-format",
                "json",
                "--log-file",
                "bureaucrat.log",
                "--manifest", "manifest.yaml",
            ],
        ):
            options = parse_options()
            self.assertEqual(options.log_level, "warning")
            self.assertEqual(options.log_format, "json")
            self.assertEqual(options.log_file, Path("bureaucrat.log"))

    def test_deploy_option_is_parsed(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--deploy", "process"],
        ):
            options = parse_options()
            self.assertEqual(options.deploy, "process")
            self.assertIsNone(options.manifest)
            self.assertIsNone(options.directory)

    def test_deploy_creates_yaml_template_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            previous_directory = Path.cwd()
            try:
                os.chdir(temporary_directory)
                exit_code = deploy_manifest("process")
                destination = Path("process.manifest.yaml")
                self.assertEqual(exit_code, 0)
                self.assertTrue(destination.is_file())
                content = destination.read_text(encoding="utf-8")
                self.assertIn("context:", content)
                self.assertIn("- type: form", content)
                self.assertIn("- type: copy", content)
                self.assertIn("- type: image_to_pdf", content)
                self.assertIn("- type: pdf_merge", content)
                self.assertIn("- type: skip", content)

                with self.assertRaisesRegex(FileExistsError, "already exists"):
                    deploy_manifest("process")
            finally:
                os.chdir(previous_directory)

    def test_deploy_accepts_manifest_yaml_and_named_manifest_yaml(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            previous_directory = Path.cwd()
            try:
                os.chdir(temporary_directory)
                deploy_manifest("manifest.yaml")
                deploy_manifest("custom.manifest.yaml")

                self.assertTrue(Path("manifest.yaml").is_file())
                self.assertTrue(Path("custom.manifest.yaml").is_file())
            finally:
                os.chdir(previous_directory)

    def test_deploy_rejects_directory_and_invalid_extension(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            previous_directory = Path.cwd()
            try:
                os.chdir(temporary_directory)
                with self.assertRaisesRegex(ValueError, "must not contain"):
                    deploy_manifest("sub/process")
                with self.assertRaisesRegex(ValueError, "'.manifest.yaml'"):
                    deploy_manifest("process.txt")
            finally:
                os.chdir(previous_directory)

    def test_manifest_and_directory_options_are_separate(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "custom.yaml", "--command", "check"],
        ):
            options = parse_options()
            self.assertEqual(options.manifest, Path("custom.yaml"))
            self.assertIsNone(options.directory)

        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--directory", "processes"],
        ):
            options = parse_options()
            self.assertIsNone(options.manifest)
            self.assertEqual(options.directory, Path("processes"))

    def test_manifest_option_rejects_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            with self.assertRaisesRegex(ValueError, "must be a file"):
                Config(
                    SimpleNamespace(
                        manifest=root,
                        directory=None,
                        root=root,
                        command="check",
                        debug=False,
                        dry_run=False,
                    )
                )

    def test_directory_finds_supported_manifest_names_recursively(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            archive = root / "Archive"
            process = archive / "XXX"
            process.mkdir(parents=True)
            (root / "Formulars").mkdir()

            manifest = process / "manifest.yaml"
            suffixed = process / "insurance.manifest.yaml"
            template = process / "manifest.template.yaml"
            ignored = process / "tasks.yaml"
            manifest.touch()
            suffixed.touch()
            template.touch()
            ignored.touch()

            found = find_manifest_files(root)
            found_recursive = find_manifest_files(root, recursive=True)

        self.assertEqual(
            found,
            [],
        )
        self.assertEqual(
            found_recursive,
            sorted([manifest.resolve(), suffixed.resolve()]),
        )

    def test_directory_validation_reports_missing_manifest_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "Archive").mkdir()
            (root / "Formulars").mkdir()

            config = SimpleNamespace(
                root=root,
                manifest=root,
                command="check",
                dry_run=False,
            )

            with self.assertLogs("bureaucrat", level=logging.INFO) as captured:
                exit_code = validate_manifest_directory(config, root)

            self.assertEqual(exit_code, 1)
            output = "\n".join(captured.output)
            self.assertIn("[NONE]", output)
            self.assertIn("0 valid, 0 invalid", output)

    def test_directory_validation_reports_valid_and_invalid_manifests(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "Archive").mkdir()
            (root / "Formulars").mkdir()

            valid_manifest = root / "manifest.yaml"
            invalid_manifest = root / "broken.manifest.yaml"
            valid_manifest.write_text(
                "context:\n  target_date: \"20261222\"\ntasks: []\n",
                encoding="utf-8",
            )
            invalid_manifest.write_text(
                "context:\n  target_date: \"20261222\"\n"
                "tasks:\n"
                "  - type: unsupported\n",
                encoding="utf-8",
            )

            config = SimpleNamespace(
                root=root,
                manifest=root,
                command="check",
                dry_run=False,
            )

            with self.assertLogs("bureaucrat", level=logging.INFO) as captured:
                exit_code = validate_manifest_directory(config, root)

            self.assertEqual(exit_code, 1)
            output = "\n".join(captured.output)
            self.assertIn("[OK]", output)
            self.assertIn("[FAIL]", output)
            self.assertIn("1 valid, 1 invalid", output)
    def test_root_option_accepts_english_flag(self):
        with patch.object(
            sys,
            "argv",
            ["bureaucrat", "--manifest", "manifest.yaml", "--command", "check",
             "--root", "custom-root"],
        ):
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
            process = inbox / "XXX"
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
            self.assertEqual(environment.current_account, "")

    def test_current_account_is_first_directory_below_archive(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workspace = Path(temporary_directory)
            archive = workspace / "Archive"
            (workspace / "Formulars").mkdir()
            process = archive / "XXX" / "ExampleProcess"
            process.mkdir(parents=True)
            (workspace / "Inbox").mkdir()
            previous_directory = Path.cwd()
            try:
                os.chdir(process)
                environment = Environment(SimpleNamespace(root=None))
            finally:
                os.chdir(previous_directory)

            self.assertEqual(environment.current_account, "XXX")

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

        self.assertIn(str(root.resolve()), str(config))


if __name__ == "__main__":
    unittest.main()
