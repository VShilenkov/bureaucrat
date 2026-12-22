
import argparse
import logging
import importlib.resources
import sys
from pathlib import Path

from .config import Config
from .environment import Environment
from .executor import BureauExecutor
from .manifest import BureauManifest
from .logging import LOG_LEVELS, emit_terminal

log = logging.getLogger(__name__)


class BureauHelpFormatter(argparse.HelpFormatter):
    pass


def parse_options():
    parser = argparse.ArgumentParser(
        description="Validate and assemble a document package",
        formatter_class=BureauHelpFormatter,
        epilog=(
            "Modes: --manifest runs one manifest, --directory validates a "
            "directory, and --deploy creates a template. --command is "
            "available only with --manifest."
        ),
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("-m", "--manifest", type=Path, default=None, help="Path to a manifest file (default: manifest.yaml)",)
    group.add_argument("-d", "--directory", type=Path, default=None, help="Directory containing manifests; incompatible with --command (default: none)",)
    group.add_argument("-e", "--deploy", type=str, default=None, help="Create a sample manifest in the current directory; incompatible with --command (default: none)",)
    parser.add_argument("-c", "--command", type=str, default=None, metavar="{check,build,clean}", help="Document operation for --manifest (default: check)", choices=["check", "build", "clean"],)
    parser.add_argument("-r", "--root", type=Path, default=None, help="Workspace root directory (must contain Formulars and Archive) (default: none)",)
    parser.add_argument("--dry-run", action="store_true", dest="dry_run", help="Do not perform write operations (default: false)")
    logging_group = parser.add_argument_group("logging")
    logging_group.add_argument(
        "--debug",
        action="store_true",
        help="Alias for --log-level debug (default: false)",
    )
    logging_group.add_argument(
        "--log-level",
        choices=tuple(LOG_LEVELS),
        default=None,
        help="Package log level (default: info; --debug alias)",
    )
    logging_format = logging_group.add_mutually_exclusive_group()
    logging_format.add_argument(
        "--log-format",
        choices=("text", "json"),
        default=None,
        help="Log output format (default: text)",
    )
    logging_format.add_argument(
        "--json",
        action="store_true",
        dest="json",
        help="Alias for --log-format json (default: false)",
    )
    logging_group.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Write complete log to a file (default: none)",
    )

    return parser.parse_args()


def find_manifest_files(directory):
    directory = directory.resolve()
    excluded_parts = {".venv", "build", "dist", "__pycache__", ".git"}
    manifests = []

    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        if any(part in excluded_parts for part in path.parts):
            continue

        name = path.name.casefold()
        is_yaml = path.suffix.casefold() in {".yaml", ".yml"}
        if not is_yaml:
            continue
        if name in {"manifest.yaml", "manifest.yml"}:
            manifests.append(path)
            continue
        if name.endswith(".manifest.yaml") or name.endswith(".manifest.yml"):
            manifests.append(path)

    return sorted(set(manifest.resolve() for manifest in manifests))


def validate_manifest_directory(config, directory):
    manifest_files = find_manifest_files(directory)
    if not manifest_files:
        emit_terminal(
            f"[NONE] No manifest files found under {directory.resolve()}",
            code="directory.no-manifests",
        )
        emit_terminal(
            "Summary: 0 valid, 0 invalid",
            code="directory.summary",
        )
        return 1

    valid = 0
    invalid = 0

    emit_terminal(
        f"Validating manifests under {directory.resolve()}",
        code="directory.start",
    )
    for manifest_path in manifest_files:
        try:
            environment = Environment(config, source=manifest_path.parent)
            manifest = BureauManifest(manifest_path, environment)
            BureauExecutor(environment, manifest)
        except Exception as error:
            invalid += 1
            emit_terminal(
                f"[FAIL] {manifest_path}: {error}",
                code="manifest.invalid",
                manifest=str(manifest_path),
            )
        else:
            valid += 1
            emit_terminal(
                f"[OK] {manifest_path}: "
                f"{len(manifest.tasks)} task(s)",
                code="manifest.valid",
                manifest=str(manifest_path),
            )

    emit_terminal(
        f"Summary: {valid} valid, {invalid} invalid",
        code="directory.summary",
    )
    return 1 if invalid else 0


def deploy_manifest(name):
    requested = Path(name)
    if requested.is_absolute():
        raise ValueError("Deploy manifest name must be relative to the current directory")
    if not requested.name or requested.parent != Path("."):
        raise ValueError("Deploy manifest name must not contain a directory")

    if not requested.suffix:
        requested = requested.with_suffix(".yaml")
    if requested.suffix.casefold() not in {".yaml", ".yml"}:
        raise ValueError("Deploy manifest name must use .yaml or .yml")

    destination = Path.cwd() / requested
    if destination.exists():
        raise FileExistsError(f"Manifest already exists: {destination}")

    template = importlib.resources.files("bureaucrat").joinpath(
        "manifest_template.yaml"
    )
    destination.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    emit_terminal(
        f"[DEPLOY] Created manifest template: {destination}",
        code="deploy.created",
    )
    return 0


def main():
    def _instantiate(cls, *args):
        try:
            obj = cls(*args)
        except Exception as e:
            log.error(str(e))
            sys.exit(1)

        log.debug(str(obj))
        return obj

    config   = _instantiate(Config, parse_options())
    if config.deploy is not None:
        try:
            return deploy_manifest(config.deploy)
        except Exception as error:
            log.error(str(error))
            return 1
    if config.directory is not None:
        return validate_manifest_directory(config, config.directory)

    env      = _instantiate(Environment, config)
    manifest = _instantiate(BureauManifest, config.manifest, env)
    executor = _instantiate(BureauExecutor, env, manifest)

    return executor.execute()


if __name__ == "__main__":
    sys.exit(main())