import logging

from .tasks import CopyTask, FormTask, ImageToPdfTask, PdfMergeTask, SkipTask
from .logging import get_run_id


log = logging.getLogger(__name__)

class BureauExecutor(object):
    __LOG_PREFIX = "BureauExecutor:"
    _TASK_TYPES = {
        "form": FormTask,
        "copy": CopyTask,
        "image_to_pdf": ImageToPdfTask,
        "pdf_merge": PdfMergeTask,
        "skip": SkipTask,
    }

    def __init__(self, environment, manifest):
        self.environment = environment
        self.manifest = manifest

    def execute(self):
        config = self.environment.config
        command = config.command
        dry_run = config.dry_run

        log.info(
            "%s Start executing %s command for %s",
            self.__LOG_PREFIX,
            command,
            self.manifest.path,
            extra={
                "code": "run.start",
                "run_id": get_run_id(),
                "manifest": str(self.manifest.path),
                "command": command,
            },
        )

        if self.manifest.header:
            for line in self.manifest.header.rstrip().splitlines():
                log.info("%s %s", self.__LOG_PREFIX, line)

        return_code = 0
        context = self.manifest.context
        output = self.manifest.path.parent / str(context["target_date"])
        generated_outputs = {}

        for definition in self.manifest.tasks:
            task_type = definition["type"]
            task_class = self._TASK_TYPES.get(task_type)
            if task_class is None:
                raise ValueError(f"Unsupported task type: {task_type}")

            task = task_class(
                self.environment,
                definition,
                command,
                dry_run,
                output,
            )
            task._generated_inputs = generated_outputs.copy()
            log.debug(
                "%s created task %s %s for command %s (dry_run=%s)",
                self.__LOG_PREFIX,
                task.number,
                task_class.__name__,
                command,
                dry_run,
            )

            if command == "check":
                for path in task._planned_outputs():
                    key = task._path_key(path)
                    if key in generated_outputs:
                        generated_outputs[key] = (path, None)
                    else:
                        generated_outputs[key] = (path, task.number)

            if task.execute():
                return_code = 1

        if self.manifest.footer:
            for line in self.manifest.footer.rstrip().splitlines():
                log.info("%s %s", self.__LOG_PREFIX, line)

        log.info(
            "summary manifest=%s command=%s exit_code=%s",
            self.manifest.path,
            command,
            return_code,
            extra={
                "code": "run.summary",
                "run_id": get_run_id(),
                "manifest": str(self.manifest.path),
                "command": command,
            },
        )

        return return_code