from settings import *
from processor_video import *
from requests import Session
import json
import os
import random
import requests
import pprint
import copy
import time
import threading
from queue import Queue, Empty
from functools import wraps
from requests.exceptions import RequestException

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None


class ThreadAwareLogger:
    def __init__(self, base_logger):
        self._base_logger = base_logger

    def _prefix(self, message):
        thread_name = threading.current_thread().name
        return f"[{thread_name}] {message}"

    def _log(self, level, message, *args, **kwargs):
        log_method = getattr(self._base_logger, level)
        log_method(self._prefix(message), *args, **kwargs)

    def debug(self, message, *args, **kwargs):
        self._log('debug', message, *args, **kwargs)

    def info(self, message, *args, **kwargs):
        self._log('info', message, *args, **kwargs)

    def warning(self, message, *args, **kwargs):
        self._log('warning', message, *args, **kwargs)

    def error(self, message, *args, **kwargs):
        self._log('error', message, *args, **kwargs)

    def exception(self, message, *args, **kwargs):
        self._log('exception', message, *args, **kwargs)

    def critical(self, message, *args, **kwargs):
        self._log('critical', message, *args, **kwargs)

    def __getattr__(self, item):
        return getattr(self._base_logger, item)


if 'logger' in globals():
    logger = ThreadAwareLogger(logger)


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
                        "%s failed on attempt %s/%s: %s. Retrying in %s seconds.",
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


class DoubaoSession(Session):
    REQUEST_TIMEOUT = REQUEST_TIMEOUT

    def __init__(self, cookies_data=None, shared_state=None):
        super().__init__()
        self.headers.update(headers)
        if cookies_data is not None:
            self.cookies.update(cookies_data)
        self.params.update(params)

        shared_state = shared_state or {}

        # 用于保存已爬取过的作品 creation_id 以及个人主页 user_id
        self.recommend_items_pool = shared_state.get("recommend_items_pool", set())
        self.user_pool = shared_state.get("user_pool", set())
        self.pending_user_pool = shared_state.get("pending_user_pool", set())
        self.io_lock = shared_state.get("io_lock", threading.Lock())
        self.progress_bar = shared_state.get("progress_bar")
        self.item_processing = shared_state.get("item_processing", set())
        self.user_processing = shared_state.get("user_processing", set())

        # Runtime paths
        self.creation_raw_dir = CREATION_RAW_DIR
        self.comment_raw_dir = COMMENT_RAW_DIR
        self.subcomment_raw_dir = SUBCOMMENT_RAW_DIR
        self.author_info_dir = AUTHOR_INFO_DIR
        self.images_dir = IMAGES_DIR
        self.crawled_items_file = CRAWLED_ITEMS_FILE
        self.crawled_users_file = CRAWLED_USERS_FILE

    @retry_request()
    def request(self, method, url, **kwargs):
        timestamp = int(time.time() * 1000)
        self.params['_rticket'] = str(timestamp)
        self.headers["x-ss-req-ticket"] = str(timestamp + 1)

        if kwargs.get("timeout") is None:
            kwargs["timeout"] = self.REQUEST_TIMEOUT

        response = super().request(method, url, **kwargs)
        response.raise_for_status()
        return response

    @retry_request()
    def _download_get(self, url, **kwargs):
        if kwargs.get("timeout") is None:
            kwargs["timeout"] = self.REQUEST_TIMEOUT

        response = requests.get(url, **kwargs)
        response.raise_for_status()
        return response

    def download(self, download_url: str, creation_id: str, type: str):
        os.makedirs(str(self.images_dir), exist_ok=True)

        if type == "image":
            file_name = f"{creation_id}.png"
        elif type == "video":
            file_name = f"{creation_id}.mp4"
        else:
            logger.error(f"Download failed for {download_url}: invalid type")
            return

        if not download_url:
            logger.warning(f"Work {creation_id} has no downloadable asset")
            return

        file_path = self.images_dir / file_name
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
            "Sec-Fetch-Dest": "image",
            "Sec-Fetch-Mode": "no-cors",
            "Sec-Fetch-Site": "cross-site",
        }

        try:
            logger.info(f"Downloading {type} {download_url}")
            with self._download_get(download_url, headers=headers) as response:
                with open(file_path, "wb") as f:
                    f.write(response.content)
        except Exception as exc:
            logger.error(f"Download failed for {download_url}: {exc}")
            return

        logger.info(f"Download completed and saved to {file_path}")
        time.sleep(random.randint(0, 1))

    def add_pending_users(self, user_ids):
        valid_user_ids = {uid.strip() for uid in user_ids if uid and uid.strip()}
        if not valid_user_ids:
            return 0

        added_count = 0
        with self.io_lock:
            for uid in valid_user_ids:
                if uid in self.user_pool or uid in self.user_processing or uid in self.pending_user_pool:
                    continue
                self.pending_user_pool.add(uid)
                added_count += 1

        return added_count

    def crawl_one_work(self, creation_id: str, mode="w"):
        # 只爬取，而不做数据解析
        os.makedirs(str(self.creation_raw_dir), exist_ok=True)

        creation_post_data = {
            "creation_ids": [
                creation_id
            ]
        }

        try:
            logger.info("正在爬取作品{}".format(creation_id))
            response = self.request(method="POST", url=DETAIL_URL, json=creation_post_data)
            creation_raw_data = response.json()
            creation_list = creation_raw_data.get("data", {}).get("creation_list", [])
            if not creation_list:
                logger.warning(f"作品{creation_id}不存在或已被删除")
                return False

            # 保存已爬取的作品 id，爬取失败的作品不保存
            with self.io_lock:
                self.recommend_items_pool.add(creation_id)

        except Exception as e:
            logger.error(f"爬取作品{creation_id}失败: {e}")
            return False

        raw_file = self.creation_raw_dir / f"{creation_id}_raw.json"
        json.dump(creation_raw_data, open(raw_file, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=4)
        logger.info(f"原始作品数据已经保存到{raw_file}中")

        new_user_ids = set()
        author_id = creation_list[0].get("author_info", {}).get("uid", "")
        if author_id:
            new_user_ids.add(author_id)

        comment_user_ids = self.crawl_comment_list(creation_id)
        new_user_ids.update(comment_user_ids)

        added_count = self.add_pending_users(new_user_ids)
        logger.info(f"作品{creation_id}新增待爬用户 {added_count} 个")

        with self.io_lock:
            with open(self.crawled_items_file, mode, encoding="utf-8") as f:
                f.write("\n".join(sorted(self.recommend_items_pool)))
        logger.info(f"更新了已爬取的帖子ID以及评论ID")
        time.sleep(random.randint(1, 3))

        return True

    def crawl_comment_list(self, creation_id: str):
        os.makedirs(str(self.comment_raw_dir), exist_ok=True)

        # 多轮爬取，异步请求
        total_raw_comment_data = []
        comment_user_ids = set()

        comment_post_data = {
            "entity_id": creation_id
        }

        logger.info(f"正在爬取作品{creation_id}的评论列表")
        try:
            response = self.request(method="POST", url=COMMENT_LIST_URL, json=comment_post_data)
            response.raise_for_status()
            comment_raw_data = response.json()

            if not comment_raw_data.get("data", {}).get("comments", []):
                logger.warning(f"作品{creation_id}的评论列表为空")
                return comment_user_ids

            total_raw_comment_data.append(comment_raw_data)

            # 持续发送请求
            while comment_raw_data.get("data", {}).get("has_more", False):
                comment_post_data["pre_offset_token"] = comment_raw_data.get("data", {}).get("next_offset_token", "")
                response = self.request(method="POST", url=COMMENT_LIST_URL, json=comment_post_data)
                response.raise_for_status()

                comment_raw_data = response.json()
                total_raw_comment_data.append(comment_raw_data)

        except Exception as e:
            logger.error(f"爬取作品{creation_id}的评论列表失败: {e}")
            return comment_user_ids

        logger.info(f"成功爬取作品{creation_id}的评论列表, 共{len(total_raw_comment_data)}条评论")

        # 爬取回复，同时增量提取用户 id
        for raw_comments in total_raw_comment_data:
            for comment in raw_comments.get("data", {}).get("comments", []):
                user_id = comment.get("creator_info", {}).get("user_id", "")
                if user_id:
                    comment_user_ids.add(user_id)

                comment_id = comment.get("comment_id", "")
                relpy_num = comment.get("reply_count", 0)
                if relpy_num > 0:
                    sub_user_ids = self.crawl_subcomment(creation_id, comment_id)
                    comment_user_ids.update(sub_user_ids)

        comment_file = self.comment_raw_dir / f"{creation_id}_raw.json"
        json.dump(total_raw_comment_data, open(comment_file, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=4)
        logger.info(f"原始评论数据已保存至{comment_file}中")
        time.sleep(random.randint(1, 3))

        return comment_user_ids

    def crawl_subcomment(self, creation_id: str, comment_id: str):
        os.makedirs(str(self.subcomment_raw_dir), exist_ok=True)

        total_raw_subcomment_data = []
        sub_user_ids = set()
        subcomment_post_data = {
            "entity_id": creation_id,
            "comment_id": comment_id
        }
        logger.info(f"正在爬取作品{creation_id}的评论{comment_id}的子评论列表")
        try:
            response = self.request(method="POST", url=APPLY_LIST_URL, json=subcomment_post_data)
            response.raise_for_status()
            subcomment_raw_data = response.json()
            total_raw_subcomment_data.append(subcomment_raw_data)

            # 持续发送请求
            while subcomment_raw_data.get("data", {}).get("has_more", False):
                subcomment_post_data["pre_offset_token"] = subcomment_raw_data.get("data", {}).get("next_offset_token",
                                                                                                   "")
                response = self.request(method="POST", url=APPLY_LIST_URL, json=subcomment_post_data)
                response.raise_for_status()

                subcomment_raw_data = response.json()
                total_raw_subcomment_data.append(subcomment_raw_data)

        except Exception as e:
            logger.error(f"爬取作品{creation_id}的评论{comment_id}的子评论列表失败: {e}")
            return sub_user_ids

        for reply_chunk in total_raw_subcomment_data:
            for reply in reply_chunk.get("data", {}).get("replies", []):
                user_id = reply.get("creator_info", {}).get("user_id", "")
                if user_id:
                    sub_user_ids.add(user_id)

        subcomment_file = self.subcomment_raw_dir / f"{creation_id}_{comment_id}_raw.json"
        json.dump(total_raw_subcomment_data,
                  open(subcomment_file, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=4)
        logger.info(f"原始子评论数据已保存至{subcomment_file}中")
        logger.info(
            f"成功爬取作品{creation_id}的评论{comment_id}的子评论列表, 共{len(total_raw_subcomment_data)}条子评论")

        time.sleep(random.randint(1, 2))
        return sub_user_ids

    def crawl_user_info(self, author_id: str):
        os.makedirs(str(self.author_info_dir), exist_ok=True)

        user_item = copy.deepcopy(user_info_format)
        user_post_data = {
            "visit_id": author_id,
            "page_size": 20,
            "cursor": "",
            "private_status": 1
        }

        logger.info(f"正在爬取用户{author_id}的信息")
        try:
            response = self.request(method="POST", url=AUTHOR_PROFILE_URL, json=user_post_data)
            response.raise_for_status()
            user_raw_data = response.json()

            if not user_raw_data.get("data", {}).get("creation_list", [0]):
                logger.warning("用户{}未发表过作品".format(author_id))
                with self.io_lock:
                    self.user_pool.add(author_id)
                    self.pending_user_pool.discard(author_id)
                    with open(self.crawled_users_file, "w", encoding="utf-8") as f:
                        f.write("\n".join(sorted(self.user_pool)))
                return

            user_item["user_id"] = user_raw_data.get("data", {}).get("creation_list", [0])[0].get("author_info",
                                                                                                  "").get("uid")
            user_item["user_name"] = user_raw_data.get("data", {}).get("creation_list", [0])[0].get("author_info",
                                                                                                    "").get("name")
            user_item["history_items_ids"] = [creation.get("creation_id", "") for creation in
                                              user_raw_data.get("data", {}).get("creation_list", [])]

            # 持续发送请求
            while user_raw_data.get("data", {}).get("has_more", False):
                user_post_data["cursor"] = user_raw_data.get("data", {}).get("next_cursor", "")
                response = self.request(method="POST", url=AUTHOR_PROFILE_URL, json=user_post_data)
                response.raise_for_status()

                user_raw_data = response.json()
                user_item["history_items_ids"].extend([creation.get("creation_id", "") for creation in
                                                       user_raw_data.get("data", {}).get("creation_list", [])])

        except Exception as e:
            logger.error(f"爬取用户{author_id}的信息失败: {e}")
            return

        with self.io_lock:
            self.user_pool.add(author_id)
            self.pending_user_pool.discard(author_id)

            author_file = self.author_info_dir / f"{author_id}.json"
            json.dump(user_item, open(author_file, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
            with open(self.crawled_users_file, "w", encoding="utf-8") as f:
                f.write("\n".join(sorted(self.user_pool)))

        logger.info(f"成功爬取用户{author_id}的信息, 共{len(user_item['history_items_ids'])}条作品")
        logger.info(f"该用户数据已保存至{author_file}中")
        logger.info(f"更新已爬取用户id到{self.crawled_users_file}")

        time.sleep(random.randint(1, 2))

    def load_crawled_items(self):
        self.creation_raw_dir.mkdir(parents=True, exist_ok=True)
        crawled_items = [file_name.split("_")[0] for file_name in os.listdir(self.creation_raw_dir)]
        self.recommend_items_pool = set(crawled_items)

    def load_crawled_author_ids(self):
        if not self.crawled_users_file.exists():
            logger.warning(f"已爬取用户文件不存在: {self.crawled_users_file}")
            return
        with open(self.crawled_users_file, "r", encoding="utf-8") as f:
            for item in f.readlines():
                self.user_pool.add(item.strip())

    def crawl_user_info_batch(self, batch_size=None):
        crawled_user_num = 0

        while True:
            with self.io_lock:
                candidate_ids = []
                for author_id in list(self.pending_user_pool):
                    if author_id in self.user_pool or author_id in self.user_processing:
                        self.pending_user_pool.discard(author_id)
                        continue

                    self.pending_user_pool.discard(author_id)
                    self.user_processing.add(author_id)
                    candidate_ids.append(author_id)

                    if batch_size is not None and len(candidate_ids) >= batch_size:
                        break

            if not candidate_ids:
                break

            for author_id in candidate_ids:
                try:
                    self.crawl_user_info(author_id)
                    crawled_user_num += 1
                finally:
                    with self.io_lock:
                        self.user_processing.discard(author_id)

        logger.info(f"本轮共爬取 {crawled_user_num} 个用户")

    def _read_history_item_ids(self, file_name=None) -> set:
        target = Path(file_name) if file_name else HISTORY_ITEM_IDS_FILE
        if not target.exists():
            logger.warning(f"history_item_ids 文件不存在: {target}")
            return set()

        with open(target, "r", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}

    def _worker_start(self, item_queue: Queue):
        while True:
            try:
                item_id = item_queue.get_nowait()
            except Empty:
                break

            claimed = False
            try:
                with self.io_lock:
                    if item_id in self.recommend_items_pool or item_id in self.item_processing:
                        logger.info(f"作品{item_id}已爬取或正在爬取，跳过")
                        continue
                    self.item_processing.add(item_id)
                    claimed = True

                success = self.crawl_one_work(creation_id=item_id, mode="w")
                if success:
                    self.crawl_user_info_batch()
                else:
                    logger.warning(f"爬取作品{item_id}失败，跳过对应用户批量爬取")
            except Exception as e:
                logger.error(f"线程处理作品{item_id}失败: {e}")
            finally:
                if claimed:
                    with self.io_lock:
                        self.item_processing.discard(item_id)
                if self.progress_bar is not None:
                    self.progress_bar.update(1)
                item_queue.task_done()

    def run(self):
        if self.author_info_dir.exists():
            logger.info(f"成功导入用户信息, 共{len(os.listdir(self.author_info_dir))}个用户信息(不包含未发表作品的用户)")

        if self.crawled_users_file.exists():
            self.load_crawled_author_ids()
            logger.info(f"成功导入已爬取用户, 共{len(self.user_pool)}个(包含未发表作品的用户)")
        else:
            logger.warning(f"{self.crawled_users_file} 不存在，初始化为空集合")

        self.creation_raw_dir.mkdir(parents=True, exist_ok=True)
        self.load_crawled_items()
        logger.info(f"成功导入已爬取作品信息, 共{len(self.recommend_items_pool)}个作品")

        history_item_ids = self._read_history_item_ids()
        pending_item_ids = [item_id for item_id in history_item_ids if item_id not in self.recommend_items_pool]
        logger.info(f"history_item_ids 共读取到 {len(history_item_ids)} 个作品，待爬取 {len(pending_item_ids)} 个")

        if not pending_item_ids:
            logger.info("没有待爬取的作品，任务结束")
            return

        input("回车继续运行")
        item_queue = Queue()
        for item_id in pending_item_ids:
            item_queue.put(item_id)

        shared_state = {
            "recommend_items_pool": self.recommend_items_pool,
            "user_pool": self.user_pool,
            "pending_user_pool": set(),
            "io_lock": self.io_lock,
            "item_processing": set(),
            "user_processing": set(),
        }

        progress_bar = tqdm(total=len(pending_item_ids), desc="Crawling creations", unit="item") if tqdm else None
        shared_state["progress_bar"] = progress_bar

        # 根据配置的 Cookie 池自动创建 worker，不再硬编码两个账号
        num_workers = min(CRAWLER_WORKERS, len(COOKIES_POOL))
        if num_workers <= 0:
            logger.error("COOKIES_POOL 为空，无法创建 crawler worker")
            return

        worker_sessions = [
            DoubaoSession(cookies_data=cookies, shared_state=shared_state)
            for cookies in COOKIES_POOL[:num_workers]
        ]

        threads = []
        for index, worker_session in enumerate(worker_sessions, start=1):
            thread = threading.Thread(
                target=worker_session._worker_start,
                args=(item_queue,),
                name=f"worker-cookie{index}",
                daemon=True
            )
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        if progress_bar is not None:
            progress_bar.close()

        logger.info(
            f"爬取结束，共完成 {len(history_item_ids) - item_queue.qsize()} / {len(history_item_ids)} 个 history_item_id"
        )

    def start(self, creation_id):
        self.crawl_one_work(creation_id=creation_id, mode="w")
        self.crawl_user_info_batch()


if __name__ == "__main__":
    session = DoubaoSession()
    session.run()
