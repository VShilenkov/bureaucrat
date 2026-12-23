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

Filename conventions are strict:

- Every deployment manifest is named `manifest.yaml` or ends with
  `.manifest.yaml`.
- Every task include is named or ends with `.include.yaml`.
- Files with other YAML names are not discovered as manifests or includes.

Example names:

```text
process.manifest.yaml
tasks.include.yaml
insurance.include.yaml
```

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
  - "TaskLibrary/example.include.yaml"

tasks:
  - type: import
    task: "ExampleOrganization::ExampleAccount::Example document image to PDF"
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

Print the package version:

```bash
bureaucrat --version
```

The examples below use the `bureaucrat` command. Every example also works
through `python -m bureaucrat`.

### Install first

Install from the repository root:

```bash
python -m pip install --upgrade .
```

Repository development setup is documented separately and uses the
repository-only package builder. It is not part of the installed Bureaucrat
CLI.

### 1. Create a new manifest

1. Open a process directory.
2. Create a complete example manifest:

```bash
bureaucrat --deploy manifest.yaml
```

For a custom basename, `.manifest.yaml` is added automatically:

```bash
bureaucrat --deploy process
```

This creates `process.manifest.yaml`. Use `--deploy manifest.yaml` to create
the conventional `manifest.yaml` name.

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
bureaucrat --manifest ./manifest.yaml --command check --root ./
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

By default, directory validation checks only manifests directly inside the
selected directory. Use `--recursive` or `-r` to include descendant
directories:

```bash
bureaucrat --directory ./Archive/XXX --recursive
```

`-r` is the short form of `--recursive`:

```bash
bureaucrat --directory ./Archive/XXX -r
```

Discovery accepts only:

- `manifest.yaml`
- `*.manifest.yaml`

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

Use the logging option package with any document command:

```bash
bureaucrat --manifest ./manifest.yaml --command check \
  --log-level debug \
  --log-format text \
  --log-file ./bureaucrat.log
```

Supported levels are `trace`, `debug`, `info`, `warning`, `error`, and
`critical`. Formats are `text` and `json`. `--json` remains as an alias for
`--log-format json`, and `--debug` remains as an alias for
`--log-level debug`.
The default level is `info`, and the default format is `text`.

## Logging design

Logging is available in both human-readable and machine-readable modes:

- stable log levels: `trace`, `debug`, `info`, `warning`, `error`;
- every event has a run identifier and stable operation code;
- task messages include task number and task name;
- paths are printed relative to the workspace or manifest when possible;
- normal output stays concise and human-readable;
- `--debug` adds resolved paths, include candidates, variable substitution,
  task planning, and ordered output generation;
- `--json` emits one structured event per line, so automation does not need
  to parse human text;
- `--log-file <path>` optionally writes the complete run separately from
  terminal output;
- secrets and non-path environment values are never automatically rendered;
- directory validation reports one event per manifest plus a final summary.

Example terminal shape:

```text
[INFO]  run=... manifest=manifest.yaml command=check
[INFO]  task=01 CopyTask [OK] Existing.Document.pdf
[WARN]  task=02 FormTask [MISSING] filled form: Organization.FILL.XXX.20261222.pdf
[ERROR] code=manifest.invalid-task Task 03 has unsupported type: unknown
[INFO]  summary valid=0 invalid=1
```

## Proposed enhancements

The following items are proposals, not implemented behavior. They can be
removed or reordered independently.

### Manifest schema and compatibility

Add an explicit manifest schema version and a small compatibility API. The
schema should define required and optional fields, accepted task-local fields,
deprecated names, and migration behavior. Validation should report the exact
field, task number, and source file instead of only the resulting Python error.

This also enables separate strict and compatibility modes: strict mode rejects
unknown fields and ambiguous directives, while compatibility mode emits
deprecation warnings.

### Machine-readable validation and build reports

Add `--json` and optional structured report files for `check`, `build`,
`clean`, and directory validation. Each report should contain:

- command and exit code;
- workspace and manifest paths;
- environment/account identity when available;
- task list with type and status;
- missing, generated, overwritten, and ambiguous paths;
- include resolution candidates;
- timing and error codes.

The text report remains the default. JSON/SARIF output makes Bureaucrat usable
from CI, editors, and wrappers without parsing log text.

### Include graph validation

Extend include loading with a resolver that reports every candidate and the
selected file. Validate the complete include graph for:

- missing files;
- nested include attempts;
- circular imports;
- duplicate account/namespace/task identifiers;
- unknown import references;
- conflicting task names;
- incompatible task fields.

Resolution should remain deterministic:

```text
launched manifest directory
Archive/<current_account>
Formulars
```

An include-origin field should be kept for diagnostics even if the manifest
data is later normalized.

### Transactional build and overwrite policy

Build operations should collect all destinations before writing. Before the
first write, Bureaucrat should detect:

- existing destination files;
- two tasks mapping to the same destination;
- paths escaping the result folder;
- missing upstream outputs;
- conflicting planned and real outputs.

Supported overwrite policies can include `fail`, `skip`, and `replace`, with
`fail` as the safest default. Writes should use temporary files and rollback
or preserve partial results according to one explicit policy.

### Profiles and account configuration

Add optional configuration profiles for account-specific values. A profile
could define default context values, include roots, and task behavior for an
account or organization. Resolution order should be explicit and documented,
for example:

```text
built-in environment
workspace profile
account profile
manifest environment
command-line overrides
```

### Archive workflow

Add an optional, explicitly enabled workflow for moving a completed process
from its organizational or process folder into `Archive/<account>/...`.
Rules should define source, destination, collision handling, date formatting,
and whether the operation is copy, move, or copy-then-confirm. This feature
must never run as a side effect of `check`.

### Watch and incremental execution

Add a watch command that observes manifest files, includes, and relevant input
files. It should recalculate only affected tasks, print one structured run
summary after each change, and avoid rebuilding unchanged outputs.

Suggested scope boundaries:

- debounce filesystem events;
- exclude build, dist, `.venv`, `.git`, and cache directories;
- support explicit watch directories for large workspaces;
- stop cleanly on interrupt;
- use the same check/build/clean executor as normal CLI runs.

### Pluggable task types

Support external task plugins that register a task type, validation schema,
check/build/clean implementation, and optional planned outputs. Plugin loading
should be declared in the manifest or package configuration and never infer
code by scanning arbitrary directories.

Each plugin result should use the same task status model:

- `ok`
- `ok-generated`
- `missing`
- `optional`
- `ambiguous`;
- `error`.

## Repository package builder

The package builder is a repository-development tool, not part of the
installed Bureaucrat business interface:

```bash
python -m bureaucrat.builder build
python -m bureaucrat.builder install
python -m bureaucrat.builder install dev
python -m bureaucrat.builder test
python -m bureaucrat.builder test -p "test_builder.py"
python -m bureaucrat.builder clean
python -m bureaucrat.builder clean --venv
```
