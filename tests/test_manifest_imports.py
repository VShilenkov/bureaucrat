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
            current_user="",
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
                root / "library" / "insurance.yaml",
                {
                    "tasks": [
                        {
                            "type": "image_to_pdf",
                            "namespace": "{task.organization}::{task.person}",
                            "name": "insurance scan",
                            "organization": "Hanse_Merkur",
                            "person": "VSH_AGT",
                            "cwd": "{environment.root}/AGT_MAG/Insurance",
                            "date": "20231008",
                            "paths": [
                                "{task.cwd}/{task.organization}.{task.person}.{task.date}.01.jpg",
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
                        "{environment.task_library}/insurance.yaml",
                    ],
                    "tasks": [
                        {"type": "skip", "name": "before import"},
                        {
                            "type": "import",
                            "task": "Hanse_Merkur::VSH_AGT::insurance scan",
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
        self.assertEqual(imported["namespace"], "Hanse_Merkur::VSH_AGT")
        self.assertEqual(len(imported["paths"]), 1)
        self.assertEqual(
            Path(imported["paths"][0]),
            root / "AGT_MAG" / "Insurance"
            / "Hanse_Merkur.VSH_AGT.20231008.01.jpg",
        )

    def test_included_task_without_namespace_is_not_exported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(
                root / "library.yaml",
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
                    "includes": ["library.yaml"],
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
                    "context": {"library_name": "library.yaml"},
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
                    "includes": ["library/missing.yaml"],
                    "tasks": [],
                },
            )

            with self.assertRaises(FileNotFoundError) as error:
                BureauManifest(root / "manifest.yaml", self._environment(root))

        self.assertEqual(
            str(error.exception),
            f"Include not found: {root.resolve() / 'library' / 'missing.yaml'}",
        )

    def test_relative_include_prefers_manifest_then_current_user_then_formulars(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            manifest_library = root / "library.yaml"
            user_library = root / "Archive" / "VSH" / "library.yaml"
            formulars_library = root / "Formulars" / "library.yaml"
            user_library.parent.mkdir(parents=True)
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
                user_library,
                {
                    "tasks": [
                        {
                            "type": "skip",
                            "namespace": "shared",
                            "name": "user task",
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
                    "includes": ["library.yaml"],
                    "tasks": [
                        {"type": "import", "task": "shared::manifest task"},
                    ],
                },
            )
            environment = self._environment(root)
            environment.current_user = "VSH"
            environment.archive = root / "Archive"
            environment.formulars = root / "Formulars"

            manifest = BureauManifest(root / "manifest.yaml", environment)

        self.assertEqual(manifest.tasks[0]["name"], "manifest task")

    def test_relative_include_falls_back_to_formulars(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            formulars_library = root / "Formulars" / "library.yaml"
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
                    "includes": ["library.yaml"],
                    "tasks": [
                        {"type": "import", "task": "shared::formulars task"},
                    ],
                },
            )
            environment = self._environment(root)
            environment.current_user = ""
            environment.archive = root / "Archive"
            environment.formulars = root / "Formulars"

            manifest = BureauManifest(root / "manifest.yaml", environment)

        self.assertEqual(manifest.tasks[0]["name"], "formulars task")

    def test_importing_unknown_task_fails_with_reference(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            self._write_yaml(root / "library.yaml", {"tasks": []})
            self._write_yaml(
                root / "manifest.yaml",
                {
                    "includes": ["library.yaml"],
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


if __name__ == "__main__":
    unittest.main()
