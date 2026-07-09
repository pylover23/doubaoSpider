import json
import os
import random
import sys
import time
import threading
from queue import Queue, Empty
from functools import wraps
from pathlib import Path

import jsonpath
import requests
from requests.exceptions import RequestException

from settings import (
    logger,
    DOWNLOAD_URL_FILE,
    DOWNLOADED_IDS_FILE,
    IMAGES_DIR,
    DOWNLOADER_WORKERS,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
    RETRY_BACKOFF,
)

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None


def retry_request(max_retries=MAX_RETRIES, delay=RETRY_DELAY, backoff=RETRY_BACKOFF):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except RequestException as exc:
                    last_error = exc
                    if attempt == max_retries:
                        break

                    sleep_seconds = delay * (backoff ** (attempt - 1))
                    logger.warning(
                        "{} failed on attempt {}/{}: {}. Retrying in {} seconds.",
                        func.__name__,
                        attempt,
                        max_retries,
                        exc,
                        sleep_seconds,
                    )
                    time.sleep(sleep_seconds)

            raise last_error

        return wrapper

    return decorator


def progress(iterable, **kwargs):
    if tqdm is None:
        return iterable
    return tqdm(iterable, **kwargs)


class DownloadSource:
    def __init__(self) -> None:
        self.source_downloaded_ids = set()
        self.download_url_json = list()

        self.task_queue = Queue()
        self.progress_bar = None
        self.progress_lock = threading.Lock()

        self.images_dir = IMAGES_DIR
        self.download_url_file = DOWNLOAD_URL_FILE
        self.downloaded_ids_file = DOWNLOADED_IDS_FILE
        self.max_workers = DOWNLOADER_WORKERS

    def extract_url(self, raw_data: dict):
        info = {}
        creation_list = raw_data.get("data", {}).get("creation_list", [])
        if creation_list:
            creation_id = jsonpath.jsonpath(raw_data, "$..creation_list[0].creation_id")
            info["creation_id"] = creation_id[0] if creation_id else ""

            image_url = jsonpath.jsonpath(raw_data, "$..creation_list[0]..image_info.raw_image.url")
            if image_url:
                info["image_url"] = image_url[0]
            else:
                info["image_url"] = ""

            video_url = jsonpath.jsonpath(raw_data, "$..creation_list[0]..video_info.download_url")
            if video_url:
                info["video_url"] = video_url[0]
            else:
                info["video_url"] = ""

            cover_image_url = jsonpath.jsonpath(raw_data, "$..creation_list[0]..cover_image.preview_img.url")
            if cover_image_url:
                info["cover_image_url"] = cover_image_url[0]
            else:
                info["cover_image_url"] = ""

            if not info["cover_image_url"] and not info["image_url"] and not info['video_url']:
                logger.warning(f"Current work {creation_id} cannot be parsed into an image or video URL")

        else:
            logger.error("Current work cannot be parsed")

        return info

    @retry_request()
    def download_get(self, url, **kwargs):
        if kwargs.get("timeout") is None:
            kwargs["timeout"] = REQUEST_TIMEOUT

        response = requests.get(url, **kwargs)
        response.raise_for_status()
        return response

    def download(self, download_url: str, creation_id: str, type: str):
        os.makedirs(str(self.images_dir), exist_ok=True)

        if type == "image":
            file_name = f"{creation_id}.png"
            sec_fetch_dest = "image"
        elif type == "video":
            file_name = f"{creation_id}.mp4"
            sec_fetch_dest = "video"
        else:
            logger.error("Download failed for {}: invalid type", download_url)
            return

        if not download_url:
            logger.warning("Work {} has no downloadable asset", creation_id)
            return

        file_path = self.images_dir / file_name
        if os.path.exists(file_path):
            logger.info("File already exists, skipping: {}", file_path)
            return

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/101.0.4951.64 Safari/537.36"
            ),
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": sec_fetch_dest,
            "Sec-Fetch-Mode": "no-cors",
            "Sec-Fetch-Site": "cross-site",
        }

        try:
            logger.info("Downloading {} {}", type, download_url)
            with self.download_get(download_url, headers=headers) as response:
                with open(file_path, "wb") as f:
                    f.write(response.content)
        except Exception as exc:
            logger.error("Download failed for {}: {}", download_url, exc)
            return

        logger.info("Download completed and saved to {}", file_path)
        time.sleep(random.randint(1, 3))

    # 导入已经下载了图片或者视频的作品 id
    def load_downloaded_ids(self):
        if not self.downloaded_ids_file.exists():
            logger.warning("Downloaded-ids file not found, starting with empty set: {}", self.downloaded_ids_file)
            self.source_downloaded_ids = set()
            return
        with open(self.downloaded_ids_file, "r", encoding="utf-8") as f:
            self.source_downloaded_ids = {item.strip() for item in f.readlines()}

    def load_download_urls(self):
        if not self.download_url_file.exists():
            raise FileNotFoundError(f"Download URL file not found: {self.download_url_file}")
        self.download_url_json = json.load(open(self.download_url_file, "r", encoding="utf-8"))

    def enqueue_tasks(self):
        for item in self.download_url_json:
            if item["image_url"]:
                self.task_queue.put((item["image_url"], item["creation_id"], "image"))
            # if item["video_url"]:
                # self.task_queue.put((item["video_url"], item["creation_id"], "video"))
            if item["cover_image_url"]:
                self.task_queue.put((item["cover_image_url"], item["creation_id"], "image"))

    def worker(self):
        while True:
            try:
                download_url, creation_id, type = self.task_queue.get(timeout=1)
            except Empty:
                break

            try:
                self.download(download_url, creation_id, type)
            finally:
                if self.progress_bar is not None:
                    with self.progress_lock:
                        self.progress_bar.update(1)
                self.task_queue.task_done()

    def run(self):
        self.load_downloaded_ids()
        logger.info("Import completed, {} works have already been downloaded", len(self.source_downloaded_ids))

        self.load_download_urls()
        logger.info("Successfully loaded the URL list to download, {} works need downloading",
                    len(self.download_url_json))

        self.enqueue_tasks()
        total_tasks = self.task_queue.qsize()
        logger.info("Generated {} download tasks", total_tasks)

        if total_tasks == 0:
            logger.info("No download tasks available")
            return

        if tqdm is not None:
            self.progress_bar = tqdm(total=total_tasks, desc="下载进度", ncols=100)

        input("Press Enter to start download tasks")

        threads = []
        for _ in range(self.max_workers):
            t = threading.Thread(target=self.worker, daemon=True)
            t.start()
            threads.append(t)

        self.task_queue.join()

        for t in threads:
            t.join(timeout=0.1)

        if self.progress_bar is not None:
            self.progress_bar.close()

        logger.info("All downloads completed")


if __name__ == "__main__":
    d = DownloadSource()
    d.run()
