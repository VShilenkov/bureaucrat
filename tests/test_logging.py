import json
import logging
import tempfile
import unittest
from pathlib import Path

from bureaucrat.logging import (
    JsonFormatter,
    TextFormatter,
    configure_logging,
)


class LoggingTests(unittest.TestCase):
    def test_version_is_exposed_by_package(self):
        import bureaucrat

        self.assertRegex(bureaucrat.__version__, r"^\d+\.\d+\.\d+$")

    def test_log_level_controls_bureaucrat_logger(self):
        configure_logging(log_level="warning")
        package_logger = logging.getLogger("bureaucrat")
        self.assertFalse(package_logger.isEnabledFor(logging.INFO))
        self.assertTrue(package_logger.isEnabledFor(logging.WARNING))

        configure_logging(log_level="trace")
        package_logger = logging.getLogger("bureaucrat")
        self.assertTrue(package_logger.isEnabledFor(5))

    def test_explicit_log_levels_are_applied(self):
        configure_logging(log_level="error")
        package_logger = logging.getLogger("bureaucrat")
        self.assertFalse(package_logger.isEnabledFor(logging.WARNING))
        self.assertTrue(package_logger.isEnabledFor(logging.ERROR))

        configure_logging(log_level="debug")
        package_logger = logging.getLogger("bureaucrat")
        self.assertTrue(package_logger.isEnabledFor(logging.DEBUG))
        self.assertEqual(logging.getLogger().level, logging.WARNING)

    def test_json_formatter_emits_structured_fields(self):
        record = logging.LogRecord(
            name="bureaucrat.tasks",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="[OK] document.pdf",
            args=(),
            exc_info=None,
        )
        record.code = "task.ok"
        record.run_id = "test-run"
        record.task_number = "01"
        record.task_name = "Copy document"
        record.task_type = "copy"

        event = json.loads(JsonFormatter().format(record))

        self.assertEqual(event["level"], "info")
        self.assertEqual(event["code"], "task.ok")
        self.assertEqual(event["run"], "test-run")
        self.assertEqual(event["task_number"], "01")
        self.assertEqual(event["task_name"], "Copy document")
        self.assertIn("[OK] document.pdf", event["message"])

    def test_text_formatter_includes_run_task_and_code(self):
        record = logging.LogRecord(
            name="bureaucrat.tasks",
            level=logging.WARNING,
            pathname=__file__,
            lineno=1,
            msg="[MISSING] input.pdf",
            args=(),
            exc_info=None,
        )
        record.code = "task.missing"
        record.run_id = "test-run"
        record.task_number = "02"
        record.task_name = "Copy input"
        record.task_type = "copy"

        output = TextFormatter().format(record)

        self.assertIn("[WARNING]", output)
        self.assertIn("run=test-run", output)
        self.assertIn("task=02 copy", output)
        self.assertIn("code=task.missing", output)

    def test_configure_logging_writes_log_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            log_file = Path(temporary_directory) / "bureaucrat.log"
            try:
                configure_logging(
                    log_file=log_file,
                    log_level="info",
                    log_format="json",
                )

                logging.getLogger("bureaucrat").info(
                    "test event",
                    extra={
                        "code": "test.event",
                        "run_id": "test-run",
                    },
                )
                root = logging.getLogger()
                for handler in root.handlers:
                    handler.flush()

                events = [
                    json.loads(line)
                    for line in log_file.read_text(
                        encoding="utf-8"
                    ).splitlines()
                    if line
                ]
            finally:
                root = logging.getLogger()
                for handler in list(root.handlers):
                    root.removeHandler(handler)
                    handler.close()
                configure_logging()

        self.assertTrue(events)
        self.assertEqual(events[-1]["code"], "test.event")
        self.assertEqual(events[-1]["message"], "test event")


if __name__ == "__main__":
    unittest.main()
