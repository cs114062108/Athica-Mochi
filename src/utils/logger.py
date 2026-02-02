import logging
import sys

"""
================== HOW TO USE LOGGER ==================
Debug: LOGGER.debug("This is a debug message")
Info : LOGGER.info("Game started")
Warn : LOGGER.warning("FPS dropped below 30")
Err  : LOGGER.error("Failed to load texture")
=======================================================
"""

DEBUG = True
from src.data.api import IS_CLOUD

def create_logger() -> logging.Logger:
    logger = logging.getLogger("BOT")
    logger.setLevel(logging.DEBUG if DEBUG else logging.WARNING)

    if logger.handlers:
        return logger

    if not IS_CLOUD:
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s", 
            datefmt="%H:%M:%S"
        )
    else:
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s", 
            datefmt="%H:%M:%S"
        )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if not IS_CLOUD:
        log_file = "log.txt"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        print("Not on cloud, logger add filehandler")
    else:
        print("On cloud, logger don't add filehandler")
        
    def error_and_exit(self, msg, *args, **kwargs):
        logging.Logger.error(self, msg, *args, **kwargs)
        sys.exit(1)
        
    logger.error = error_and_exit.__get__(logger, logging.Logger)
    
    return logger


Logger = create_logger()