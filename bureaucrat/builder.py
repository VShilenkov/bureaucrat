import argparse
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path


class PackageBuilder:
    def __init__(self, repository=None, python=None):
        self.repository = (
            Path(repository).resolve()
            if repository is not None
            else Path(__file__).resolve().parent.parent
        )
        self.python = Path(python).resolve() if python is not None else Path(sys.executable)

    def run(self, arguments):
        subprocess.run(
            [str(self.python), *arguments],
            cwd=self.repository,
            check=True,
        )

    def build(self, outdir="dist"):
        destination = self.repository / outdir
        destination.mkdir(parents=True, exist_ok=True)

        if importlib.util.find_spec("build") is None:
            self.run(["-m", "pip", "install", "--upgrade", "build"])

        self.run(["-m", "build", "--outdir", str(destination)])

    def install(self, dev=False):
        if dev:
            venv = self.repository / ".venv"
            venv_python = self._venv_python(venv)
            if not venv_python.is_file():
                self.run(["-m", "venv", str(venv)])
                venv_python = self._venv_python(venv)

            subprocess.run(
                [
                    str(venv_python),
                    "-m",
                    "pip",
                    "install",
                    "--upgrade",
                    "pip",
                    "setuptools",
                    "wheel",
                ],
                cwd=self.repository,
                check=True,
            )
            subprocess.run(
                [
                    str(venv_python),
                    "-m",
                    "pip",
                    "install",
                    "--editable",
                    f"{self.repository}[dev]",
                ],
                cwd=self.repository,
                check=True,
            )
            print(f"Development environment ready: {venv}")
            return

        self.run(["-m", "pip", "install", "--upgrade", str(self.repository)])

    def test(self, pattern="test*.py"):
        self.run(
            [
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-t",
                ".",
                "-p",
                pattern,
                "-v",
            ]
        )

    @staticmethod
    def _venv_python(venv):
        windows_python = venv / "Scripts" / "python.exe"
        if windows_python.is_file():
            return windows_python
        return venv / "bin" / "python"

    def clean(self, include_venv=False):
        for directory_name in ("build", "dist"):
            directory = self.repository / directory_name
            if directory.exists():
                shutil.rmtree(directory)

        for egg_info in self.repository.rglob("*.egg-info"):
            if ".venv" in egg_info.parts:
                continue
            if egg_info.is_dir():
                shutil.rmtree(egg_info)

        for cache in self.repository.rglob("__pycache__"):
            if ".venv" in cache.parts:
                continue
            if cache.is_dir():
                try:
                    shutil.rmtree(cache)
                except OSError as error:
                    print(
                        f"warning: could not remove cache {cache}: {error}",
                        file=sys.stderr,
                    )

        if include_venv:
            venv = self.repository / ".venv"
            if venv.exists():
                shutil.rmtree(venv)


def parse_args(arguments=None):
    parser = argparse.ArgumentParser(
        description="Build, install, test, or clean the Bureaucrat Python package",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("build", help="Build wheel and source distribution")
    test_parser = subparsers.add_parser(
        "test",
        help="Run the unittest suite",
    )
    test_parser.add_argument(
        "-p",
        "--pattern",
        default="test*.py",
        help="Unittest discovery file pattern",
    )

    install_parser = subparsers.add_parser(
        "install",
        help="Install the package",
    )
    install_parser.add_argument(
        "mode",
        nargs="?",
        choices=("dev",),
        help="Use dev mode for editable installation",
    )
    install_parser.add_argument(
        "--dev",
        action="store_true",
        help="Use an editable development installation",
    )

    clean_parser = subparsers.add_parser(
        "clean",
        help="Remove package build artifacts",
    )
    clean_parser.add_argument(
        "--venv",
        action="store_true",
        help="Also remove the repository .venv",
    )

    return parser, parser.parse_args(arguments)


def main(arguments=None):
    parser, options = parse_args(arguments)
    builder = PackageBuilder()

    try:
        if options.command == "build":
            builder.build()
        elif options.command == "install":
            builder.install(dev=options.dev or options.mode == "dev")
        elif options.command == "test":
            builder.test(pattern=options.pattern)
        elif options.command == "clean":
            builder.clean(include_venv=options.venv)
        else:
            parser.error("unknown command")
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
