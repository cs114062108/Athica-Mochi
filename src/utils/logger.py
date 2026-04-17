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

# --- 429 Rate Limit Error Filter (In case a large HTML in log) ---
class RateLimitFilter(logging.Filter):
    """
    Self-defined filter: if Log contains large HTML or specific Rate Limit keywords, covert it into a short hint
    """
    def filter(self, record):
        msg = record.getMessage()
        # 如果訊息中包含 HTML 標籤或是 Discord 的錯誤頁面特徵
        if "<!DOCTYPE html>" in msg or "Rate limited" in msg:
            # 你可以選擇直接不顯示 (Return False) 
            # 或者修改 record.msg 讓它只顯示簡短的一行
            record.msg = "⚠️ [Discord API] detected 429 Rate Limit (HTML content ignored)"
            record.args = () # 清空參數避免格式化錯誤
        return True


def create_logger(name: str = "BOT", file: str = "log.txt") -> logging.Logger:
    logger = logging.getLogger(name)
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

    # Filter
    logger.addFilter(RateLimitFilter())
    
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