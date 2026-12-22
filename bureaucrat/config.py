import logging
import sys
from pathlib import Path

from .logging import configure_logging

class Config(object):
    __LOG_PREFIX='Config:'

    def __init__(self, options):
        self.debug = bool(getattr(options, 'debug', False))
        self.manifest = (
            getattr(options, 'manifest', None).absolute()
            if getattr(options, 'manifest', None) is not None
            else None
        )
        self.directory = (
            getattr(options, 'directory', None).absolute()
            if getattr(options, 'directory', None) is not None
            else None
        )
        self.deploy = getattr(options, 'deploy', None)
        self.json_output = bool(getattr(options, 'json', False))
        log_file = getattr(options, 'log_file', None)
        self.log_file = Path(log_file).expanduser().resolve() if log_file else None
        self.root = getattr(options, 'root', None)
        self.command = options.command
        self.dry_run = bool(getattr(options, 'dry_run', False))

        if sum(value is not None for value in (self.manifest, self.directory, self.deploy)) > 1:
            raise ValueError(
                "ERROR: Use --manifest, --directory, or --deploy, not multiple"
            )

        if self.deploy is not None:
            pass
        elif self.directory is not None:
            if not self.directory.exists():
                raise FileNotFoundError(
                    f"ERROR: Manifest directory not found: {self.directory}"
                )
            if not self.directory.is_dir():
                raise ValueError(
                    f"ERROR: Manifest directory must be a directory: "
                    f"{self.directory}"
                )
        else:
            if self.manifest is None:
                self.manifest = Path("manifest.yaml").absolute()
            if not self.manifest.exists():
                raise FileNotFoundError(
                    f"ERROR: Manifest file not found: {self.manifest}"
                )
            if not self.manifest.is_file():
                raise ValueError(
                    f"ERROR: Manifest path must be a file: {self.manifest}"
                )

        if self.manifest is not None and not self.manifest.is_file():
            raise ValueError(
                f"ERROR: Manifest path must be a file: {self.manifest}"
            )


        self._configure_logger()

    def _configure_logger(self):
        configure_logging(
            debug=self.debug,
            json_output=self.json_output,
            log_file=self.log_file,
        )

    def __str__(self):
        return (
            "%s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n" % (
                self.__LOG_PREFIX,
                'debug', self.debug,
                'json', self.json_output,
                'log_file', self.log_file,
                'manifest', self.manifest,
                'directory', self.directory,
                'deploy', self.deploy,
                'root', self.root,
                'command', self.command,
                'dry_run', self.dry_run,
            )
        )