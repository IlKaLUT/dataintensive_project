import json
import logging
from datetime import datetime


class custom_logger(logging.Formatter):
    def format(self, record):
        timestamp = datetime.fromtimestamp(record.created).isoformat()
        level = record.levelname
        logger = record.name
        message = record.getMessage()
        request_id = getattr(record, "request_id", None)
        method = getattr(record, "method", None)
        path = getattr(record, "path", None)
        status = getattr(record, "status", None)
        duration = getattr(record, "duration", None)
        messagedict = {
            "timestamp": timestamp,
            "level": level,
            "logger": logger,
            "message": message,
            "request id": request_id,
            "method": method,
            "path": path,
            "status": status,
            "duration": duration,
        }
        exception = getattr(record, "exception", None)
        if exception:
            messagedict["exception"] = exception
        return json.dumps(messagedict, default=str)


def setup_logging():
    log = logging.getLogger()
    log.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(custom_logger())
    if not log.handlers:
        log.addHandler(handler)
