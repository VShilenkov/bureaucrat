import re
from pathlib import Path
from typing import Any

import yaml

from .file_types import is_include_file, is_manifest_file


_VARIABLE_EXPRESSION = re.compile(
    r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*"
)


def resolve(value, variables):
    if not isinstance(value, str):
        return value

    # Resolve nested references recursively and track the chain to report cycles.
    def resolve_expression(expression, references):
        if _VARIABLE_EXPRESSION.fullmatch(expression) is None:
            raise ValueError(f"Invalid variable expression: {{{expression}}}")

        name = expression
        if name in references:
            raise ValueError(f"Circular variable reference: {{{name}}}")

        result = variables
        for part in name.split("."):
            if not isinstance(result, dict) or part not in result:
                raise ValueError(f"Unknown variable: {{{name}}}")
            result = result[part]

        if isinstance(result, str):
            result = resolve_string(result, references | {name})

        return str(result)

    def resolve_string(text, references=frozenset()):
        return re.sub(
            r"\{([^{}]+)\}",
            lambda match: resolve_expression(match.group(1), references),
            text,
        )

    return resolve_string(value)


class BureauManifest(object):
    __LOG_PREFIX = "BureauManifest:"

    def __init__(self, path, environment):
        self.path = Path(path)
        if not is_manifest_file(self.path):
            raise ValueError(
                "Manifest file name must be 'manifest.yaml' or end with "
                "'.manifest.yaml'"
            )

        with self.path.open(encoding="utf-8") as stream:
            raw_data = yaml.safe_load(stream)

        if not isinstance(raw_data, dict):
            raise ValueError("Manifest must contain a YAML mapping")

        self.data: dict[str, Any] = raw_data
        manifest_environment = self._mapping("environment")
        self.environment = {
            **manifest_environment,
            "root": str(environment.root),
            "source": str(environment.source),
            "formulars": str(environment.formulars),
            "archive": str(environment.archive),
            "inbox": str(environment.inbox),
            "current_account": environment.current_account,
        }
        self.environment = self._normalize(
            self.environment,
            {"environment": self.environment},
        )
        self.context = self._normalize(
            self._mapping("context"),
            {
                "context": self.data.get("context", {}),
                "environment": self.environment,
            },
        )
        variables = {
            "context": self.context,
            "environment": self.environment,
        }

        included_tasks = self._load_includes(self.data.get("includes", []))
        raw_tasks = self._raw_tasks()
        self.tasks = self._expand_imports(raw_tasks, included_tasks, variables)
        self.tasks = self._validate_tasks(self.tasks)

        metadata = {
            key: value
            for key, value in raw_data.items()
            if key not in {"tasks", "forms", "copy", "includes", "context", "environment"}
        }
        self.data = self._normalize(metadata, variables)
        self.data["environment"] = self.environment
        self.data["context"] = self.context
        self.data["includes"] = [
            str(include_path) for include_path in self.resolved_include_paths
        ]
        self.data["tasks"] = self.tasks
        self.instructions = self.data.get("instructions", "")
        self.header = self.data.get("header", "")
        self.footer = self.data.get("footer", "")

    def _mapping(self, name):
        value = self.data.get(name, {})
        if not isinstance(value, dict):
            raise ValueError(f"Manifest field '{name}' must be a mapping")
        return value

    def _list(self, name):
        value = self.data.get(name, [])
        if not isinstance(value, list):
            raise ValueError(f"Manifest field '{name}' must be a list")
        if not all(isinstance(item, dict) for item in value):
            raise ValueError(f"Items in manifest field '{name}' must be mappings")
        return value

    def _resolve_include_paths(self, includes):
        if not isinstance(includes, list) or not all(
            isinstance(include, str) for include in includes
        ):
            raise ValueError("Manifest field 'includes' must be a list of paths")

        paths = []
        for include in includes:
            resolved = Path(resolve(include, {"environment": self.environment}))

            if resolved.is_absolute():
                paths.append(resolved.resolve())
                continue

            candidates = []
            candidates.append(self.path.parent / resolved)
            current_account = self.environment.get("current_account")
            if current_account:
                candidates.append(
                    Path(self.environment["archive"]) / current_account / resolved
                )
            candidates.append(
                Path(self.environment["formulars"]) / resolved
            )

            for candidate in candidates:
                candidate = candidate.resolve()
                if candidate.is_file():
                    paths.append(candidate)
                    break
            else:
                paths.append(candidates[0].resolve())
        return paths

    def _load_includes(self, includes):
        self.resolved_include_paths = self._resolve_include_paths(includes)
        tasks_by_name = {}

        for include_path in self.resolved_include_paths:
            if not include_path.is_file():
                raise FileNotFoundError(f"Include not found: {include_path}")
            if not is_include_file(include_path):
                raise ValueError(
                    "Include file name must end with '.include.yaml'"
                )

            with include_path.open(encoding="utf-8") as stream:
                include_data = yaml.safe_load(stream)

            if not isinstance(include_data, dict):
                raise ValueError(
                    f"Included task file must contain a YAML mapping: {include_path}"
                )
            if "includes" in include_data:
                raise ValueError(
                    f"Nested includes are not supported: {include_path}"
                )

            include_tasks = include_data.get("tasks", [])
            if not isinstance(include_tasks, list) or not all(
                isinstance(task, dict) for task in include_tasks
            ):
                raise ValueError(
                    f"Included file field 'tasks' must be a list of mappings: {include_path}"
                )

            for index, task in enumerate(include_tasks, start=1):
                if "namespace" not in task:
                    continue
                if "name" not in task:
                    raise ValueError(
                        f"Included task {index} in {include_path} requires "
                        "'name'"
                    )

                normalized = self._normalize_task(
                    task,
                    {"environment": self.environment},
                    index,
                )
                namespace = normalized["namespace"]
                name = normalized["name"]
                if not isinstance(namespace, str) or not namespace:
                    raise ValueError(
                        f"Included task {index} in {include_path} has an invalid namespace"
                    )
                if not isinstance(name, str) or not name:
                    raise ValueError(
                        f"Included task {index} in {include_path} has an invalid name"
                    )

                key = f"{namespace}::{name}"
                if key in tasks_by_name:
                    raise ValueError(
                        f"Duplicate included task identifier '{key}' "
                        f"in {include_path}"
                    )
                tasks_by_name[key] = task

        return tasks_by_name

    def _normalize_task(self, definition, variables, index):
        task = {**definition, "number": f"{index:02d}"}
        task_variables = {**variables, "task": task}
        return {
            key: self._normalize(value, task_variables)
            for key, value in task.items()
        }

    def _expand_imports(self, tasks, included_tasks, variables):
        expanded = []
        for task in tasks:
            index = len(expanded) + 1
            if task.get("type") != "import":
                expanded.append(self._normalize_task(task, variables, index))
                continue

            normalized_import = self._normalize_task(task, variables, index)
            reference = normalized_import.get("task")
            if not isinstance(reference, str):
                raise ValueError(
                    f"Task {index} (import) requires a string field 'task'"
                )

            namespace, separator, name = reference.rpartition("::")
            if not separator or not namespace or not name:
                raise ValueError(
                    f"Task {index} (import) field 'task' must be "
                    "'namespace::name'"
                )

            template = included_tasks.get(reference)
            if template is None:
                raise ValueError(
                    f"Task {index} imports unknown task: {reference}"
                )

            expanded.append(self._normalize_task(template, variables, index))

        return expanded

    def _normalize(
        self,
        value,
        variables,
        task_definition=False,
        task_index=None,
    ) -> Any:
        if isinstance(value, dict):
            if task_definition:
                # Task-local substitutions can use generated task.number and task fields.
                value = {**value, "number": f"{task_index:02d}"}
                variables = {**variables, "task": value}
            return {
                key: self._normalize(
                    item,
                    variables,
                    key in {"tasks", "forms", "copy"},
                )
                for key, item in value.items()
            }
        if isinstance(value, list):
            if task_definition:
                return [
                    self._normalize(item, variables, True, index)
                    for index, item in enumerate(value, start=1)
                ]
            return [
                self._normalize(item, variables)
                for item in value
            ]
        return resolve(value, variables)

    def _raw_tasks(self):
        if "tasks" in self.data:
            tasks = self._list("tasks")
        else:
            # Accept the earlier split form/copy sections as shorthand for tasks.
            tasks = [{"type": "form", **item} for item in self._list("forms") 
                ] + [{"type": "copy", **item} for item in self._list("copy") ]

        return tasks

    def _validate_tasks(self, tasks):
        required_fields = {
            "form": "filled_pattern",
            "copy": None,
            "image_to_pdf": None,
            "pdf_merge": "inputs",
            "skip": None,
        }
        for index, task in enumerate(tasks, start=1):
            task_type = task.get("type")
            if task_type not in required_fields:
                raise ValueError(
                    f"Task {index} has unsupported type: {task_type}"
                )
            if task_type in {"copy", "image_to_pdf"}:
                has_path = "path" in task
                has_paths = "paths" in task
                if has_path == has_paths:
                    raise ValueError(
                        f"Task {index} ({task_type}) requires exactly one of 'path' or 'paths'"
                    )
                if has_path and not isinstance(task["path"], str):
                    raise ValueError(
                        f"Task {index} ({task_type}) field 'path' must be a string"
                    )
                if has_paths and (
                    not isinstance(task["paths"], list)
                    or not task["paths"]
                    or not all(isinstance(path, str) for path in task["paths"])
                ):
                    raise ValueError(
                        f"Task {index} ({task_type}) field 'paths' must be a non-empty list of strings"
                    )
                continue

            required_field = required_fields[task_type]
            if required_field and required_field not in task:
                raise ValueError(
                    f"Task {index} ({task_type}) requires '{required_field}'"
                )

        return tasks

    def dump(self):
        return yaml.safe_dump(
            self.data,
            allow_unicode=True,
            sort_keys=False,
        )

    def __str__(self):
        return (
            "%s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s" % (
                self.__LOG_PREFIX,
                "path", self.path,
                "context", self.context,
                "tasks", [task["type"] for task in self.tasks],
            )
        )