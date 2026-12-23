import argparse
import importlib.resources
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .config import Config
from .environment import Environment
from .executor import BureauExecutor
from .logging import LOG_LEVELS, TRACE, emit_terminal
from .manifest import BureauManifest
from .file_types import is_manifest_file


log = logging.getLogger(__name__)


class BureauHelpFormatter(argparse.HelpFormatter):
    pass


@dataclass(frozen=True)
class CliOptions:
    manifest: Path | None
    directory: Path | None
    recursive: bool
    deploy: str | None
    command: str | None
    root: Path | None
    dry_run: bool
    log_level: str
    log_format: str
    log_file: Path | None
    version: bool


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and assemble a document package",
        formatter_class=BureauHelpFormatter,
        epilog=(
            "Modes: --manifest runs one manifest, --directory validates a "
            "directory, and --deploy creates a template."
        ),
    )

    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "-m",
        "--manifest",
        type=Path,
        help="Path to a manifest file (default: manifest.yaml)",
    )
    modes.add_argument(
        "-d",
        "--directory",
        type=Path,
        help="Directory containing manifests",
    )
    modes.add_argument(
        "-e",
        "--deploy",
        help="Create a sample manifest in the current directory",
    )

    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Search descendant directories in --directory mode",
    )
    parser.add_argument(
        "-c",
        "--command",
        choices=("check", "build", "clean"),
        help="Document operation for --manifest (default: check)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        help="Workspace root directory",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not perform write operations",
    )

    logging_group = parser.add_argument_group("logging")
    logging_level = logging_group.add_mutually_exclusive_group()
    logging_level.add_argument(
        "--log-level",
        choices=tuple(LOG_LEVELS),
        default="info",
        help="Package log level (default: info)",
    )
    logging_level.add_argument(
        "--debug",
        action="store_const",
        const="debug",
        dest="log_level",
        default=argparse.SUPPRESS,
        help="Alias for --log-level debug",
    )

    logging_format = logging_group.add_mutually_exclusive_group()
    logging_format.add_argument(
        "--log-format",
        choices=("text", "json"),
        default="text",
        help="Log output format (default: text)",
    )
    logging_format.add_argument(
        "--json",
        action="store_const",
        const="json",
        dest="log_format",
        default=argparse.SUPPRESS,
        help="Alias for --log-format json",
    )

    logging_group.add_argument(
        "--log-file",
        type=Path,
        help="Write complete log to a file",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print Bureaucrat version and exit",
    )

    return parser


def parse_options(argv: list[str] | None = None) -> CliOptions:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is not None and args.manifest is None:
        parser.error("--command is only compatible with --manifest")
    if args.recursive and args.directory is None:
        parser.error("--recursive is only compatible with --directory")

    return CliOptions(
        manifest=args.manifest,
        directory=args.directory,
        recursive=args.recursive,
        deploy=args.deploy,
        command=args.command,
        root=args.root,
        dry_run=args.dry_run,
        log_level=args.log_level,
        log_format=args.log_format,
        log_file=args.log_file,
        version=args.version,
    )


def find_manifest_files(directory, recursive=False):
    directory = directory.resolve()
    excluded_parts = {".venv", "build", "dist", "__pycache__", ".git"}
    manifests = []
    paths = directory.rglob("*") if recursive else directory.iterdir()

    for path in paths:
        if not path.is_file():
            continue
        if any(part in excluded_parts for part in path.parts):
            continue
        if is_manifest_file(path):
            manifests.append(path)

    return sorted(set(path.resolve() for path in manifests))


def validate_manifest_directory(config, directory, recursive=False):
    manifest_files = find_manifest_files(directory, recursive=recursive)
    if not manifest_files:
        emit_terminal(
            f"[NONE] No manifest files found under {directory.resolve()}",
            code="directory.no-manifests",
        )
        emit_terminal("Summary: 0 valid, 0 invalid", code="directory.summary")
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
                f"[OK] {manifest_path}: {len(manifest.tasks)} task(s)",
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
        requested = Path(f"{requested.name}.manifest.yaml")
    elif requested.name.lower() == "manifest.yaml":
        pass
    elif not requested.name.lower().endswith(".manifest.yaml"):
        raise ValueError(
            "Deploy manifest name must be 'manifest.yaml' or end with "
            "'.manifest.yaml'"
        )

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
    options = parse_options()

    if options.version:
        print(__version__)
        return 0

    def _instantiate(cls, *args, **kwargs):
        try:
            obj = cls(*args, **kwargs)
        except Exception as error:
            log.error(str(error))
            sys.exit(1)
        log.debug(str(obj))
        return obj

    config = _instantiate(Config, options)

    if options.log_level in {"debug", "trace"}:
        level = TRACE if options.log_level == "trace" else logging.DEBUG
        emit_terminal(
            f"Bureaucrat version: {__version__}",
            level=level,
            code="app.version",
        )

    if config.deploy is not None:
        try:
            return deploy_manifest(config.deploy)
        except Exception as error:
            log.error(str(error))
            return 1
    if config.directory is not None:
        return validate_manifest_directory(
            config,
            config.directory,
            recursive=options.recursive,
        )

    environment = _instantiate(
        Environment,
        config,
        source=options.manifest.parent if options.manifest is not None else None,
    )
    manifest = _instantiate(BureauManifest, config.manifest, environment)
    executor = _instantiate(BureauExecutor, environment, manifest)
    return executor.execute()


if __name__ == "__main__":
    sys.exit(main())
