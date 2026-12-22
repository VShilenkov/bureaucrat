from pathlib import Path

from .logging import configure_logging


class Config:
    LOG_PREFIX = "Config:"

    def __init__(self, options):
        self.manifest = self._absolute_option(getattr(options, "manifest", None))
        self.directory = self._absolute_option(getattr(options, "directory", None))
        self.deploy = getattr(options, "deploy", None)
        self.root = self._absolute_option(getattr(options, "root", None))

        self.command = getattr(options, "command", "check")
        self.dry_run = bool(getattr(options, "dry_run", False))

        log_file = getattr(options, "log_file", None)
        self.log_file = (
            Path(log_file).expanduser().resolve()
            if log_file is not None
            else None
        )
        self.log_level = getattr(options, "log_level", "info")
        self.log_format = getattr(options, "log_format", "text")

        self.mode = self._validate_mode()
        self._configure_logging()

    @staticmethod
    def _absolute_option(value):
        return Path(value).expanduser().resolve() if value is not None else None

    def _validate_mode(self):
        selected = [
            name
            for name, value in (
                ("manifest", self.manifest),
                ("directory", self.directory),
                ("deploy", self.deploy),
            )
            if value is not None
        ]
        if len(selected) > 1:
            raise ValueError(
                "ERROR: Use --manifest, --directory, or --deploy, not multiple"
            )

        if "deploy" in selected:
            return "deploy"

        if "directory" in selected:
            if not self.directory.exists():
                raise FileNotFoundError(
                    f"ERROR: Manifest directory not found: {self.directory}"
                )
            if not self.directory.is_dir():
                raise ValueError(
                    f"ERROR: Manifest directory must be a directory: "
                    f"{self.directory}"
                )
            return "directory"

        if self.manifest is None:
            self.manifest = Path("manifest.yaml").resolve()

        if not self.manifest.exists():
            raise FileNotFoundError(
                f"ERROR: Manifest file not found: {self.manifest}"
            )
        if not self.manifest.is_file():
            raise ValueError(
                f"ERROR: Manifest path must be a file: {self.manifest}"
            )
        return "manifest"

    def _configure_logging(self):
        configure_logging(
            log_file=self.log_file,
            log_level=self.log_level,
            log_format=self.log_format,
        )

    def __str__(self):
        fields = (
            ("mode", self.mode),
            ("manifest", self.manifest),
            ("directory", self.directory),
            ("deploy", self.deploy),
            ("root", self.root),
            ("command", self.command),
            ("dry_run", self.dry_run),
            ("log_level", self.log_level),
            ("log_format", self.log_format),
            ("log_file", self.log_file),
        )
        lines = [self.LOG_PREFIX]
        lines.extend(f"   {name:<16}= {value}" for name, value in fields)
        return "\n".join(lines)