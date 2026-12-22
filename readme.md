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
from an organizational folder inside the workspace or any other descendant.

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
  current_account: "<Archive account>"
```

`current_account` is the first directory below `Archive` when the process is
launched from `Archive/<account_name>/...`. Outside `Archive` it is an empty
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
  - "TaskLibrary/example.yaml"

tasks:
  - type: import
    task: "ExampleOrganization::ExamplePerson::Example document image to PDF"
```

For a relative include path, Bureaucrat searches:

1. relative to the launched manifest directory;
2. `Archive/<current_account>/<relative-path>`;
3. `Formulars/<relative-path>`.

Absolute include paths are used directly. Include paths may use
`{environment.*}`, but not `{context.*}` or `{task.*}`.

Included files contain a top-level `tasks` list. Only tasks with both
`namespace` and `name` are exported. The import reference uses
`namespace::name`; an unknown reference or duplicate identifier is an error.
Nested includes are not supported.

The imported definition replaces the `import` task and receives its final task
number after expansion.

## Use cases

The examples below use the `bureaucrat` command. Every example also works
through `python -m bureaucrat`.

### Install first

Install from the repository root:

```bash
python -m pip install --upgrade .
```

For editable development installation:

```bash
python -m bureaucrat install dev
```

### 1. Create a new manifest

1. Open a process directory.
2. Create a complete example manifest:

```bash
bureaucrat --deploy manifest.yaml
```

For a custom basename, the `.yaml` extension is added automatically:

```bash
bureaucrat --deploy process
```

The short form is `-e`:

```bash
bureaucrat -e manifest.yml
```

The command creates the file only when it does not exist yet. It never
overwrites an existing manifest.

### 2. Edit the manifest

1. Open the generated file.
2. Replace `context` values such as `account`, `process_id`, and `target_date`.
3. Replace or remove example tasks.
4. Define input paths through absolute paths or the workspace variables:
   `environment.archive`, `environment.formulars`, `environment.inbox`,
   `environment.root`, `environment.source`, and `environment.current_account`.
5. Add an `includes` entry when reusable task definitions should be imported.

The result folder is:

```text
<manifest directory>/<context.target_date>
```

### 3. Validate one manifest

Run Bureaucrat from the process directory:

```bash
bureaucrat --manifest ./manifest.yaml --command check
```

The `check` command validates task definitions and inspects inputs and
planned outputs without creating the package. Use `--dry-run` to keep build
and clean operations from changing files:

```bash
bureaucrat --manifest ./manifest.yaml --command build --dry-run
```

Use `--root <folder>` when Bureaucrat cannot find the workspace containing
`Archive` and `Formulars` automatically:

```bash
bureaucrat --manifest ./manifest.yaml --root ./ --command check
```

### 4. Build a package from one manifest

1. Validate the manifest first.
2. Ensure every required input exists.
3. Run the build:

```bash
bureaucrat --manifest ./manifest.yaml --command build
```

The result is written under
`<manifest directory>/<context.target_date>`.

To preview build actions without writing files:

```bash
bureaucrat --manifest ./manifest.yaml --command build --dry-run
```

To remove generated files declared by the tasks:

```bash
bureaucrat --manifest ./manifest.yaml --command clean
```

### 5. Validate a directory and all descendants

To validate every discoverable manifest below a directory:

```bash
bureaucrat --directory ./Archive/XXX
```

The short form is `-d`:

```bash
bureaucrat -d ./Archive/XXX
```

Discovery is recursive and accepts:

- `manifest.yaml`
- `manifest.yml`
- `*.manifest.yaml`
- `*.manifest.yml`

Directories named `.venv`, `build`, `dist`, `__pycache__`, or `.git` are
skipped.

For every found file the report prints:

```text
[OK]   <manifest-path>: <task-count> task(s)
[FAIL] <manifest-path>: <error>
```

The final line is:

```text
Summary: <valid-count> valid, <invalid-count> invalid
```

The directory mode returns exit code `1` when at least one manifest is invalid
or no manifests are found.

Use `--debug` with any document command for diagnostic logging:

```bash
bureaucrat --manifest ./manifest.yaml --command check --debug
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
