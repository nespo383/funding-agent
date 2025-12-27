"""
utils/logger.py
Logger strutturato.
"""

import sys
import logging
from pathlib import Path
from datetime import datetime

from config import settings


class Colors:
    RESET = "\033[0m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    GRAY = "\033[90m"


class ColoredFormatter(logging.Formatter):
    LEVEL_COLORS = {
        logging.DEBUG: Colors.GRAY,
        logging.INFO: Colors.GREEN,
        logging.WARNING: Colors.YELLOW,
        logging.ERROR: Colors.RED,
    }
    
    def format(self, record):
        color = self.LEVEL_COLORS.get(record.levelno, Colors.RESET)
        timestamp = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        formatted = f"{Colors.GRAY}[{timestamp}]{Colors.RESET} "
        formatted += f"{color}{record.levelname:8}{Colors.RESET} | "
        formatted += record.getMessage()
        return formatted


_loggers = {}

def get_logger(name: str = "funding_agent") -> logging.Logger:
    if name in _loggers:
        return _loggers[name]
    
    logger = logging.getLogger(name)
    
    if logger.handlers:
        _loggers[name] = logger
        return logger
    
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(ColoredFormatter())
    logger.addHandler(console_handler)
    
    if settings.LOG_FILE:
        try:
            log_path = Path(settings.LOG_FILE)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_path, encoding='utf-8')
            file_handler.setLevel(level)
            logger.addHandler(file_handler)
        except Exception:
            pass
    
    logger.propagate = False
    _loggers[name] = logger
    return logger


def info(msg: str, name: str = "funding_agent"):
    get_logger(name).info(msg)

def warning(msg: str, name: str = "funding_agent"):
    get_logger(name).warning(msg)

def error(msg: str, name: str = "funding_agent"):
    get_logger(name).error(msg)
