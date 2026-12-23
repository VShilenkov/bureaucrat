import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import yaml

from bureaucrat.manifest import BureauManifest


class ManifestImportsTests(unittest.TestCase):
    def _environment(self, root):
        return SimpleNamespace(
            root=root,
            source=root,
            formulars=root / "Formulars",
            archive=root / "Archive",
            inbox=root / "Inbox",
            current_account="",
        )

    def _write_yaml(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(data, sort_keys=False),
            encoding="utf-8",
        )

    def test_import_expands_template_and_numbers_final_tasks(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(
                root / "library" / "example.include.yaml",
                {
                    "tasks": [
                        {
                            "type": "image_to_pdf",
                            "namespace": "{task.organization}::{task.account}",
                            "name": "example scan",
                            "organization": "ExampleOrganization",
                            "account": "ExampleAccount",
                            "cwd": "{environment.root}/ExampleProcess/Documents",
                            "date": "20231008",
                            "paths": [
                                "{task.cwd}/{task.organization}.{task.account}.{task.date}.01.jpg",
                            ],
                        },
                    ],
                },
            )
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "context": {"target_date": "20261016"},
                    "environment": {
                        "task_library": "{environment.root}/library",
                    },
                    "includes": [
                        "{environment.task_library}/example.include.yaml",
                    ],
                    "tasks": [
                        {"type": "skip", "name": "before import"},
                        {
                            "type": "import",
                            "task": "ExampleOrganization::ExampleAccount::example scan",
                        },
                        {"type": "skip", "name": "after import"},
                    ],
                },
            )

            manifest = BureauManifest(
                root / "manifest.yaml",
                self._environment(root),
            )

        self.assertEqual(
            [task["type"] for task in manifest.tasks],
            ["skip", "image_to_pdf", "skip"],
        )
        imported = manifest.tasks[1]
        self.assertEqual(imported["number"], "02")
        self.assertEqual(
            imported["namespace"],
            "ExampleOrganization::ExampleAccount",
        )
        self.assertEqual(len(imported["paths"]), 1)
        self.assertEqual(
            Path(imported["paths"][0]),
            root / "ExampleProcess" / "Documents"
            / "ExampleOrganization.ExampleAccount.20231008.01.jpg",
        )

    def test_included_task_without_namespace_is_not_exported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(
                root / "library.include.yaml",
                {
                    "tasks": [
                        {"type": "skip", "name": "local-only task"},
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "exported task",
                        },
                    ],
                },
            )
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.include.yaml"],
                    "tasks": [
                        {"type": "import", "task": "shared::exported task"},
                    ],
                },
            )

            manifest = BureauManifest(
                root / "manifest.yaml",
                self._environment(root),
            )

        self.assertEqual(
            manifest.tasks,
            [
                {
                    "type": "skip",
                    "namespace": "shared",
                    "name": "exported task",
                    "number": "01",
                }
            ],
        )

    def test_include_path_cannot_use_context_variables(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "context": {"library_name": "library.include.yaml"},
                    "includes": ["{context.library_name}"],
                    "tasks": [],
                },
            )

            with self.assertRaisesRegex(ValueError, "Unknown variable"):
                BureauManifest(root / "manifest.yaml", self._environment(root))

    def test_missing_include_fails_with_resolved_path(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library/missing.include.yaml"],
                    "tasks": [],
                },
            )

            with self.assertRaises(FileNotFoundError) as error:
                BureauManifest(root / "manifest.yaml", self._environment(root))

        self.assertEqual(
            str(error.exception),
            f"Include not found: {root.resolve() / 'library' / 'missing.include.yaml'}",
        )

    def test_relative_include_prefers_manifest_then_current_account_then_formulars(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_library = root / "library.include.yaml"
            account_library = root / "Archive" / "XXX" / "library.include.yaml"
            account_library.parent.mkdir(parents=True)
            formulars_library = root / "Formulars" / "library.include.yaml"
            formulars_library.parent.mkdir(parents=True)
            self._write_yaml(
                manifest_library,
                {
                    "tasks": [
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "manifest task",
                        }
                    ]
                },
            )
            self._write_yaml(
                account_library,
                {
                    "tasks": [
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "account task",
                        }
                    ]
                },
            )
            self._write_yaml(
                formulars_library,
                {
                    "tasks": [
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "formulars task",
                        }
                    ]
                },
            )
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.include.yaml"],
                    "tasks": [
                        {"type": "import", "task": "shared::manifest task"},
                    ],
                },
            )
            environment = self._environment(root)
            environment.current_account = "XXX"
            environment.archive = root / "Archive"
            environment.formulars = root / "Formulars"

            manifest = BureauManifest(root / "manifest.yaml", environment)

        self.assertEqual(manifest.tasks[0]["name"], "manifest task")

    def test_relative_include_falls_back_to_formulars(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            formulars_library = root / "Formulars" / "library.include.yaml"
            formulars_library.parent.mkdir(parents=True)
            self._write_yaml(
                formulars_library,
                {
                    "tasks": [
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "formulars task",
                        }
                    ]
                },
            )
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.include.yaml"],
                    "tasks": [
                        {"type": "import", "task": "shared::formulars task"},
                    ],
                },
            )
            environment = self._environment(root)
            environment.current_account = ""
            environment.archive = root / "Archive"
            environment.formulars = root / "Formulars"

            manifest = BureauManifest(root / "manifest.yaml", environment)

        self.assertEqual(manifest.tasks[0]["name"], "formulars task")

    def test_importing_unknown_task_fails_with_reference(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(root / "library.include.yaml", {"tasks": []})
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.include.yaml"],
                    "tasks": [
                        {"type": "import", "task": "unknown::task"},
                    ],
                },
            )

            with self.assertRaisesRegex(
                ValueError,
                "imports unknown task: unknown::task",
            ):
                BureauManifest(root / "manifest.yaml", self._environment(root))

    def test_manifest_filename_must_follow_convention(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            bad_manifest = root / "process.yaml"
            bad_manifest.write_text("tasks: []\n", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                "'.manifest.yaml'",
            ):
                BureauManifest(
                    bad_manifest,
                    self._environment(root),
                )

    def test_include_filename_must_follow_convention(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            bad_include = root / "library.yaml"
            self._write_yaml(bad_include, {"tasks": []})
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.yaml"],
                    "tasks": [],
                },
            )

            with self.assertRaisesRegex(
                ValueError,
                "'.include.yaml'",
            ):
                BureauManifest(
                    root / "manifest.yaml",
                    self._environment(root),
                )


if __name__ == "__main__":
    unittest.main()
