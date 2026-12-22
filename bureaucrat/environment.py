import pathlib
import sys

class Environment(object):
    __LOG_PREFIX="Environment:"

    def __init__(self, config):
        if config.root is not None:
            self.root = pathlib.Path(config.root).resolve()
        else:
            if getattr(sys, "frozen", False):
                self.root = pathlib.Path(sys.executable).parent
            else:
                self.root = self._find_workspace_root(pathlib.Path.cwd().resolve())
        self.source = pathlib.Path.cwd()
        self.config = config
        self.formulars = self.root / "Formulars"
        self.archive = self.root / "Archive"
        self.inbox = self.root / "Inbox"
        self.current_user = self._find_current_user()
        for name, directory in (
            ("Archive", self.archive),
            ("Formulars", self.formulars),
        ):
            if not directory.is_dir():
                raise FileNotFoundError(
                    f"{name} directory not found: {directory}"
                )

    @staticmethod
    def _find_workspace_root(start):
        for candidate in (start, *start.parents):
            if all(
                (candidate / name).is_dir()
                for name in ("Archive", "Formulars")
            ):
                return candidate
        return start

    def _find_current_user(self):
        try:
            relative = pathlib.Path.cwd().resolve().relative_to(
                self.archive.resolve()
            )
        except (OSError, RuntimeError, ValueError):
            return ""
        if not relative.parts:
            return ""
        return relative.parts[0]

    def __str__(self):
        return (
            "%s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n"
            "   %-16s = %s\n" % (
                self.__LOG_PREFIX,
                'root', self.root,
                'source', self.source,
                'formulars', self.formulars,
                'archive', self.archive,
                'inbox', self.inbox,
                'current_user', self.current_user,
            )
        )