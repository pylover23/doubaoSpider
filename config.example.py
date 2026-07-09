"""
Configuration template for DoubaoSpider.

Copy this file to `config.py` and fill in your own credentials, device
fingerprints and runtime paths. `config.py` is ignored by Git and will not
be uploaded to any public repository.
"""

# ---------------------------------------------------------------------------
# Network proxy (optional). Leave empty or set to None if no proxy is used.
# ---------------------------------------------------------------------------
PROXIES = {
    # "https": "127.0.0.1:7890",
    # "http": "127.0.0.1:7890",
}

# ---------------------------------------------------------------------------
# Common query parameters attached to every request.
# These values are device/account fingerprints and must be obtained from
# your own HTTP capture. Do NOT reuse the values from the template.
# ---------------------------------------------------------------------------
REQUEST_PARAMS = {
    "ac": "wifi",
    "aid": "",
    "app_name": "nova_ai",
    "carrier_region": "cn",
    "cdid": "",
    "channel": "beta",
    "device_brand": "",
    "device_id": "",
    "device_platform": "android",
    "device_type": "",
    "dora_bond_count": "0",
    "dora_status": "0",
    "dpi": "240",
    "flow_app_variant": "doubao",
    "flow_sdk_version": "",
    "has_dora_device": "0",
    "iid": "",
    "is_new_user": "0",
    "lang": "zh",
    "language": "zh",
    "manifest_version_code": "",
    "os": "android",
    "os_api": "",
    "os_version": "",
    "pkg_type": "release_version",
    "region": "CN",
    "resolution": "",
    "ssmix": "a",
    "sys_region": "CN",
    "tz_name": "Asia/Shanghai",
    "uid": "",
    "update_version_code": "",
    "use-olympus-account": "1",
    "user_is_login": "1",
    "version_code": "",
    "version_name": "",
}

# ---------------------------------------------------------------------------
# HTTP headers. Signing fields such as x-ladon/x-argus/x-gorgon/x-perseus
# expire quickly and must be refreshed before each run. Put your freshly
# captured headers here.
# ---------------------------------------------------------------------------
HEADERS = {
    "x-ss-stub": "",
    "accept-encoding": "gzip",
    "x-tt-request-tag": "t=1;n=0",
    "req_biz_id": "Social",
    "x-ttnet-req-biz-id": "Social",
    "x-vc-bdturing-sdk-version": "4.1.1.cn",
    "sdk-version": "2",
    "x-tt-token": "",
    "passport-sdk-version": "505180",
    "user-agent": "",
    "x-ladon": "",
    "x-khronos": "",
    "x-argus": "",
    "x-gorgon": "",
    "x-perseus": "",
    "x-helios": "",
    "x-medusa": "",
    "content-type": "application/json",
}

# ---------------------------------------------------------------------------
# Cookie pool. Each element will be used to spawn one worker thread.
# Add as many accounts as you need. At least one entry is required.
# ---------------------------------------------------------------------------
COOKIES_POOL = [
    {
        # "sessionid": "...",
        # "sessionid_ss": "...",
        # "sid_tt": "...",
        # ... other cookie fields
    },
]

# ---------------------------------------------------------------------------
# Runtime paths (relative to the project root by default).
# ---------------------------------------------------------------------------
PATHS = {
    # Input
    "history_item_ids_file": "data/new_history_item_ids.txt",
    "downloaded_ids_file": "data/downloaded_creation_ids.txt",
    "download_url_file": "data/to_download_url_partial.json",

    # Output
    "creation_raw_dir": "data/creation_raw",
    "comment_raw_dir": "data/comment_list_raw",
    "subcomment_raw_dir": "data/subcomment_list_raw",
    "author_info_dir": "data/author_info",
    "images_dir": "data/images",
    "logs_dir": "logs",

    # State / bookkeeping
    "crawled_items_file": "data/recommend_items_pool.txt",
    "crawled_users_file": "data/users_crawled.txt",
}

# ---------------------------------------------------------------------------
# Concurrency and request settings.
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT = 10
CRAWLER_WORKERS = 2          # Number of concurrent crawler workers (<= len(COOKIES_POOL))
DOWNLOADER_WORKERS = 5       # Number of concurrent download workers
MAX_RETRIES = 3
RETRY_DELAY = 1
RETRY_BACKOFF = 2
