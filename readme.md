# Bureaucrat

Bureaucrat validates and assembles document packages from YAML manifests.
It provides the `bureaucrat` console command and `python -m bureaucrat`.

## Workspace

The workspace root has two required directories:

```text
<root>/
├── Archive/
└── Formulars/
```

`Inbox` is optional and is not used to identify the workspace.

When `--root` is omitted, Bureaucrat searches the launch directory and its
parents for `Archive` and `Formulars`. The search also works when launched
from `Inbox/VSH`, `Inbox/MLI`, or another workspace subdirectory.

Use `--root <folder>` to specify the workspace explicitly.

## Environment variables

Manifests may use these application-provided variables:

```yaml
environment:
  root: "<workspace root>"
  source: "<process current directory>"
  archive: "<workspace root>/Archive"
  formulars: "<workspace root>/Formulars"
  inbox: "<workspace root>/Inbox"
  current_user: "<Archive user>"
```

`current_user` is the first directory below `Archive` when the process is
launched from `Archive/<user_name>/...`. Outside `Archive` it is an empty
string.

## Manifest

Use [manifest.template.yaml](./manifest.template.yaml) as the starting point.
It documents the supported task types:

- `form`
- `copy`
- `image_to_pdf`
- `pdf_merge`
- `skip`

The output folder is `<manifest-directory>/<context.target_date>`.
Absolute paths may be used directly. Relative path behavior for individual
task fields is documented in the template and in task implementation.

During `check`, a missing input is reported as `[OK-GENERATED]` if an earlier
task is planned to produce it in manifest order. Only earlier tasks count;
ambiguous or unmatched planned outputs remain missing.

## Includes

The `includes` field loads reusable task definitions from YAML files:

```yaml
includes:
  - "TaskLibrary/insurance.yaml"

tasks:
  - type: import
    task: "Hanse_Merkur::VSH_AGT::AGT Versicherungsschein img -> pdf"
```

For a relative include path, Bureaucrat searches:

1. relative to the launched manifest directory;
2. `Archive/<current_user>/<relative-path>`;
3. `Formulars/<relative-path>`.

Absolute include paths are used directly. Include paths may use
`{environment.*}`, but not `{context.*}` or `{task.*}`.

Included files contain a top-level `tasks` list. Only tasks with both
`namespace` and `name` are exported. The import reference uses
`namespace::name`; an unknown reference or duplicate identifier is an error.
Nested includes are not supported.

The imported definition replaces the `import` task and receives its final task
number after expansion.

## Running

Install the package normally:

```bash
python -m pip install --upgrade .
```

Run it from a directory containing the manifest and document inputs:

```bash
bureaucrat --manifest ./manifest.yaml --command check
python -m bureaucrat --manifest ./manifest.yaml --command check
```

Passing `--directory` validates all discoverable manifest files under that
directory:

```bash
bureaucrat --directory ./Archive/VSH
```

Discovery accepts `manifest.yaml`, `manifest.yml`, `*.manifest.yaml`, and
`*.manifest.yml`. Build, dependency, Git, and virtual-environment directories
are skipped. The command prints `[OK]` or `[FAIL]` for every discovered
manifest and ends with a valid/invalid summary. It returns exit code 1 if any
manifest fails or none are found.

Commands:

```text
--command check   inspect inputs and planned outputs
--command build   assemble the package
--command clean   remove generated outputs
--dry-run         perform no write operations
--debug           enable diagnostic logging
```

## Package builder

The package builder is available through the package module:

```bash
python -m bureaucrat build
python -m bureaucrat install
python -m bureaucrat install dev
python -m bureaucrat test
python -m bureaucrat test -p "test_builder.py"
python -m bureaucrat clean
python -m bureaucrat clean --venv
```

- `build` creates wheel and source distributions in `dist/`.
- `install` installs into the active Python environment.
- `install dev` creates `.venv` and installs the project editable.
- `test` runs unittest discovery in `tests/`.
- `clean` removes build artifacts.
- `clean --venv` also removes `.venv`.
