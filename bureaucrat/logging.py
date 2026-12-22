import json
import logging
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


TRACE = 5
logging.addLevelName(TRACE, "TRACE")

_run_id = uuid.uuid4().hex[:12]


def get_run_id():
    return _run_id


class JsonFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "code": getattr(record, "code", "generic"),
            "run": getattr(record, "run_id", _run_id),
            "message": record.getMessage(),
        }
        for name in (
            "task_number",
            "task_name",
            "task_type",
            "manifest",
            "command",
        ):
            value = getattr(record, name, None)
            if value is not None:
                event[name] = value
        if record.exc_info:
            event["exception"] = self.formatException(record.exc_info)
        return json.dumps(event, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def format(self, record):
        context = [f"run={getattr(record, 'run_id', _run_id)}"]
        task_number = getattr(record, "task_number", None)
        task_name = getattr(record, "task_name", None)
        task_type = getattr(record, "task_type", None)
        if task_number is not None:
            task_context = f"task={task_number}"
            if task_type:
                task_context += f" {task_type}"
            if task_name:
                task_context += f" name={task_name}"
            context.append(task_context)
        code = getattr(record, "code", None)
        if code:
            context.append(f"code={code}")
        prefix = " ".join(context)
        return f"[{record.levelname}] {prefix} {record.getMessage()}"


def configure_logging(debug=False, json_output=False, log_file=None):
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    level = logging.DEBUG if debug else logging.INFO
    root.setLevel(level)

    terminal = logging.StreamHandler(sys.stdout)
    terminal.setFormatter(
        JsonFormatter() if json_output else TextFormatter()
    )
    root.addHandler(terminal)

    if log_file:
        path = Path(log_file).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(
            JsonFormatter() if json_output else TextFormatter()
        )
        root.addHandler(file_handler)

    logging.captureWarnings(True)


def event(level, message, code="generic", logger=None, **context):
    selected_logger = logger or logging.getLogger("bureaucrat")
    extra = {
        "code": code,
        "run_id": _run_id,
    }
    extra.update(context)
    selected_logger.log(level, message, extra=extra)


def emit_terminal(message, level=logging.INFO, code="generic", **context):
    root = logging.getLogger()
    json_output = any(
        isinstance(handler.formatter, JsonFormatter)
        for handler in root.handlers
    )
    if json_output:
        event(level, message, code=code, **context)
    else:
        print(message)
