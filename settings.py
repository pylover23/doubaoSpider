"""
Shared constants and runtime configuration for DoubaoSpider.

Sensitive credentials and environment-specific values (cookies, signing
headers, device fingerprints, proxies, local paths) are read from `config.py`,
which is NOT tracked by Git. See `config.example.py` for the required format.
"""

import time
import sys
from pathlib import Path

from loguru import logger


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
RECOMMEND_URL = "https://api-normal.doubao.com/creativity/community/creation/recommend"
COMMENT_LIST_URL = "https://api-normal.doubao.com/creativity/community/comment/list"
APPLY_LIST_URL = "https://api-normal.doubao.com/creativity/community/comment/reply_list"
DETAIL_URL = "https://api-normal.doubao.com/creativity/community/creation/mget"
AUTHOR_PROFILE_URL = "https://api-normal.doubao.com/alice/profile/creation/list"


# ---------------------------------------------------------------------------
# Data templates
# ---------------------------------------------------------------------------
recommend_item_data_format = {
    "item_id": "",           # creation_id
    "item_title": "",
    "item_text": "",         # prompt
    "page_figure": "",       # figure created by AI (png/mp4 filename)
    "page_figure_url": "",
    "used_number": 0,
    "like_number": 0,
    "comment_number": 0,
    "creation_time": "",     # generated to Beijing time
    "author_id": "",         # author_uid
    "author_name": "",
    "comments": []
}

comment_list_data_format = {
    "comment_id": "",
    "user_id": "",
    "user_name": "",
    "comment_time": "",
    "comment_content": "",
    "like_comment_number": 0,
    "reply_number": 0,
    "subcomment": []
}


user_info_format = {
    "user_id": "",
    "user_name": "",
    "history_items_ids": []
}


# ---------------------------------------------------------------------------
# Load private runtime configuration from config.py
# ---------------------------------------------------------------------------
try:
    from config import (
        PROXIES,
        REQUEST_PARAMS,
        HEADERS,
        COOKIES_POOL,
        PATHS,
        REQUEST_TIMEOUT,
        CRAWLER_WORKERS,
        DOWNLOADER_WORKERS,
        MAX_RETRIES,
        RETRY_DELAY,
        RETRY_BACKOFF,
    )
except ImportError as exc:
    # Provide a clear, actionable error message when config.py is missing.
    raise ImportError(
        "Could not import runtime configuration. "
        "Please copy `config.example.py` to `config.py`, fill in your own "
        "credentials, device fingerprints and paths, then run again."
    ) from exc


# Dynamic fields that must be refreshed on every request
params = dict(REQUEST_PARAMS)
params["_rticket"] = str(int(time.time() * 1000))

headers = dict(HEADERS)
headers["x-ss-req-ticket"] = str(int(time.time() * 1000) + 1)


# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent

def _resolve(path_str: str) -> Path:
    """Return an absolute Path; resolve relative paths against PROJECT_ROOT."""
    p = Path(path_str)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p.resolve()


CREATION_RAW_DIR = _resolve(PATHS["creation_raw_dir"])
COMMENT_RAW_DIR = _resolve(PATHS["comment_raw_dir"])
SUBCOMMENT_RAW_DIR = _resolve(PATHS["subcomment_raw_dir"])
AUTHOR_INFO_DIR = _resolve(PATHS["author_info_dir"])
IMAGES_DIR = _resolve(PATHS["images_dir"])
LOGS_DIR = _resolve(PATHS["logs_dir"])

HISTORY_ITEM_IDS_FILE = _resolve(PATHS["history_item_ids_file"])
DOWNLOADED_IDS_FILE = _resolve(PATHS["downloaded_ids_file"])
DOWNLOAD_URL_FILE = _resolve(PATHS["download_url_file"])
CRAWLED_ITEMS_FILE = _resolve(PATHS["crawled_items_file"])
CRAWLED_USERS_FILE = _resolve(PATHS["crawled_users_file"])


# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)

LOGS_DIR.mkdir(parents=True, exist_ok=True)

logger.remove()
logger.add(
    sys.stdout,
    format=LOG_FORMAT,
    level="INFO",
    colorize=True
)
logger.add(
    str(LOGS_DIR / "app_{time:YYYY-MM-DD}.log"),
    format=LOG_FORMAT,
    level="DEBUG",
    rotation="00:00",
    compression="zip",
    encoding="utf-8"
)


__all__ = [
    # API endpoints
    "RECOMMEND_URL",
    "COMMENT_LIST_URL",
    "APPLY_LIST_URL",
    "DETAIL_URL",
    "AUTHOR_PROFILE_URL",
    # Data templates
    "recommend_item_data_format",
    "comment_list_data_format",
    "user_info_format",
    # Network
    "PROXIES",
    "params",
    "headers",
    "COOKIES_POOL",
    # Paths
    "PROJECT_ROOT",
    "CREATION_RAW_DIR",
    "COMMENT_RAW_DIR",
    "SUBCOMMENT_RAW_DIR",
    "AUTHOR_INFO_DIR",
    "IMAGES_DIR",
    "LOGS_DIR",
    "HISTORY_ITEM_IDS_FILE",
    "DOWNLOADED_IDS_FILE",
    "DOWNLOAD_URL_FILE",
    "CRAWLED_ITEMS_FILE",
    "CRAWLED_USERS_FILE",
    # Runtime settings
    "REQUEST_TIMEOUT",
    "CRAWLER_WORKERS",
    "DOWNLOADER_WORKERS",
    "MAX_RETRIES",
    "RETRY_DELAY",
    "RETRY_BACKOFF",
    # Logger
    "logger",
]
