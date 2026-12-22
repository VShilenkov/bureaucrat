import pathlib

class Environment(object):
    __LOG_PREFIX="Environment:"

    def __init__(self, config, source=None):
        if config.root is not None:
            self.root = pathlib.Path(config.root).resolve()
        else:
            launch_directory = (
                pathlib.Path(source).resolve()
                if source is not None
                else pathlib.Path.cwd().resolve()
            )
            if launch_directory.is_file():
                launch_directory = launch_directory.parent
            self.root = self._find_workspace_root(launch_directory)
        self.source = (
            pathlib.Path(source).resolve()
            if source is not None
            else pathlib.Path.cwd().resolve()
        )
        self.config = config
        self.formulars = self.root / "Formulars"
        self.archive = self.root / "Archive"
        self.inbox = self.root / "Inbox"
        self.current_account = self._find_current_account(self.source)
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

    def _find_current_account(self, location):
        try:
            location = pathlib.Path(location).resolve()
            if location.is_file():
                location = location.parent
            relative = location.relative_to(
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
                'current_account', self.current_account,
            )
        )