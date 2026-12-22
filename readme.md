## Manifest template

Use [manifest.template.yaml](./manifest.template.yaml) as a starting point for
a document package. It shows every supported task type (`form`, `copy`,
`image_to_pdf`, `pdf_merge`, and `skip`), including the single-file and
multiple-file forms for `copy` and `image_to_pdf`.

The document workspace is organized as one root with `Archive` and `Formulars`.
Documents accumulated under `Archive`, reusable templates under `Formulars`,
and optionally documents being processed can be placed under `Inbox`.

The output folder is the manifest's directory followed by `context.target_date`.
Relative paths for `form.source`, `copy`, and `image_to_pdf` are resolved from
the process current working directory. Relative `pdf_merge.inputs` and
`pdf_merge.output` are instead resolved from the output folder. See the
template comments for absolute paths, environment, context, and task variables.

During `check`, a missing path input (or a `form.filled_pattern` match) is
reported as `[OK-GENERATED]` when an earlier `copy`, `image_to_pdf`, or
`pdf_merge` task in the manifest is expected to produce that path. This follows
manifest order, which is also the order used by `build`; a task's outputs count
only when its own inputs are present or generated earlier in the chain.
Unmatched or ambiguous planned outputs remain missing.

## Reusing tasks with includes

The manifest's `includes` field accepts a list of YAML task-library paths.
Include paths can use `{environment.*}` variables, but not `{context.*}` or
`{task.*}`.

Relative include paths are resolved in this order:

1. relative to the launched manifest's directory
2. `Archive/<current_user>/<relative-path>` when `current_user` is set
3. `Formulars/<relative-path>`
Included files contain a top-level `tasks` list. Tasks with a `namespace` and
`name` are available for import; tasks without a `namespace` remain private to
the include file and are not exported.

For example, an included task can define its namespace from its own fields:

```yaml
tasks:
  - type: image_to_pdf
    namespace: "{task.organization}::{task.person}"
    name: "AGT Versicherungsschein img -> pdf"
    cwd: "{environment.root}/AGT_MAG/Insurance"
    date: "20231008"
    organization: "Hanse_Merkur"
    person: "VSH_AGT"
    paths:
      - "{task.cwd}/{task.organization}.{task.person}.357139550C00012_Versicherungsschein.{task.date}.01.jpg"
      - "{task.cwd}/{task.organization}.{task.person}.357139550C00012_Versicherungsschein.{task.date}.02.jpg"
```

Import the task where it should occur in the main manifest. The reference is
`namespace::name`; if the namespace itself contains `::`, the final separator
before the task name identifies the boundary:

```yaml
includes:
  - "TaskLibrary/insurance.yaml"

tasks:
  - type: import
    task: "Hanse_Merkur::VSH_AGT::AGT Versicherungsschein img -> pdf"
```

The imported definition replaces the `import` task and receives its final task
number after expansion. Imports may be used more than once. Include files
cannot include other files, and duplicate `namespace`/`name` identifiers or
unknown import references are manifest errors. A missing include file is
reported with its resolved path.

## Installing as a Python package

Bureaucrat is installed as a normal Python package. It provides both the
`bureaucrat` console command and `python -m bureaucrat`.

Use the central package builder from the repository root:

```bash
python scripts/bureaucrat.py build
python scripts/bureaucrat.py install
python scripts/bureaucrat.py install dev
python scripts/bureaucrat.py clean
```

The same commands are available through the package module:

```bash
python -m bureaucrat.builder build
python -m bureaucrat.builder install
python -m bureaucrat.builder install dev
python -m bureaucrat.builder clean
```

`build` creates wheel and source distributions in `dist/`.
`install` performs a normal installation into the active Python environment.
`install dev` creates `.venv` if needed and installs the source tree editable.
`install --dev` is accepted as the explicit dev-mode spelling.
`clean` removes build artifacts. `clean --venv` also removes `.venv`.

Run Bureaucrat from any directory that contains a manifest and document files:

```powershell
bureaucrat --manifest .\manifest.yaml --command check
```

```bash
bureaucrat --manifest ./manifest.yaml --command check
```

You can also call the package without the console launcher:

```bash
python -m bureaucrat --manifest ./manifest.yaml --command check
```

The workspace has two required sibling directories:

```text
<root>/
├── Archive/
└── Formulars/
```

`Archive` stores accumulated documents and `Formulars` contains reusable
document templates. `Inbox` is optional and may be absent.

When `--root` is omitted, Bureaucrat searches the process working directory
and its parents for a workspace containing `Archive` and `Formulars`.
`Inbox` is optional and is not required to identify the workspace.
This supports running the command from folders such as
`<root>/Inbox/VSH` or `<root>/Inbox/MLI`. Use `--root <folder>` to select a
workspace explicitly.

Manifest environment variables expose these locations:

```yaml
environment:
  archive: "{environment.archive}"
  inbox: "{environment.inbox}"
  formulars: "{environment.formulars}"
  current_user: "{environment.current_user}"
```

`current_user` is filled from the first directory below `Archive` when the
process is launched from `Archive/<user_name>/...`. For example, launching
from `Archive/VSH/AGT_MAG` sets `current_user` to `VSH`. Outside `Archive`,
including inside `Inbox`, it is an empty string. Inbox does not currently add
its own paths or variables to task processing.

The directories remain external runtime data and are not packaged into the
Python distribution.

Use `--command build` to assemble the package or `--command clean` to remove
generated files. Add `--debug` for diagnostic output.

## Local development

Create an isolated `.venv` and install the source tree in editable mode.
Editable installation lets the package use changes in the working directory
without rebuilding or reinstalling it.

```bash
python scripts/bureaucrat.py install dev
```

Then run the code directly from the repository:

```bash
bureaucrat --manifest ./manifest.yaml --command check
python -m bureaucrat --manifest ./manifest.yaml --command check
python -m unittest discover -s tests -t . -v
```

The editable environment includes the project dependencies and development
build tooling. Its `.venv` directory is local and excluded from Git.