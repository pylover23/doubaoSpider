# DoubaoSpider

A robust, multi-threaded data collection pipeline for Doubao (豆包), a Chinese multimodal generative-AI community app. The project was built to support large-scale research on generative recommendation and multimodal content analysis.

> **Note on data & credentials**: This repository contains only the crawler code. All sensitive runtime configuration (cookies, signing headers, device fingerprints and local data paths) is stored in `config.py`, which is excluded from version control. See `config.example.py` for the required format.

## Project Highlights

- **Million-scale data collection**: Ran continuously for more than 20 days and collected over 1 million records.
- **Multimodal support**: Crawls post metadata, text prompts, images, video covers and full videos.
- **High concurrency**: Multi-threaded workers with shared state, locks and a task queue.
- **Resilience**: Exponential-backoff retry, request timeouts, progress bars and incremental de-duplication.
- **Separation of concerns**: Raw-data crawling, structured-data extraction and media downloading are decoupled into independent modules.

## Architecture

```
┌─────────────────────┐     ┌─────────────────────┐     ┌─────────────────────┐
│  doubaoSpider_      │────▶│   processor_video   │────▶│ doubaoSpider_       │
│  crawler.py         │     │   (data extraction) │     │ media_downloader.py │
│  - fetch posts      │     │                     │     │  - download images  │
│  - fetch comments   │     │                     │     │    / videos         │
│  - fetch user info  │     │                     │     │                     │
└─────────────────────┘     └─────────────────────┘     └─────────────────────┘
```

| Module | Responsibility |
|--------|----------------|
| `doubaoSpider_crawler.py` | HTTP session management, multi-threaded crawling of posts/comments/replies and user profiles. |
| `processor_video.py` | Extract structured fields from raw JSON responses (prompts, like counts, media URLs, author info, etc.). |
| `doubaoSpider_media_downloader.py` | Consume extracted URL lists and download images/videos concurrently. |
| `settings.py` | API endpoints, data templates, path helpers and shared logger configuration. |
| `config.py` *(private)* | Credentials, device fingerprints, proxy and local paths. |

## Tech Stack

- Python 3.10+
- `requests` + `requests.Session` for connection pooling
- `loguru` for structured logging
- `tqdm` for progress bars
- `jsonpath` for flexible JSON field extraction
- Multi-threading with `queue.Queue` and shared locks

## Installation

```bash
git clone https://github.com/<your-username>/doubaoSpider.git
cd doubaoSpider
pip install -r requirements.txt
```

## Configuration

1. Copy the template:

```bash
cp config.example.py config.py
```

2. Fill in your own values in `config.py`:
   - `PROXIES` – optional HTTP/HTTPS proxy.
   - `REQUEST_PARAMS` – device and account query parameters.
   - `HEADERS` – request headers including signing tokens.
   - `COOKIES_POOL` – one or more cookie dictionaries; each spawns one crawler worker.
   - `PATHS` – input/output directories and bookkeeping files.

> Signing fields such as `x-ladon`, `x-argus`, `x-gorgon`, `x-perseus`, `x-helios`, `x-medusa` and `x-tt-token` expire quickly. Refresh them from a fresh HTTP capture before each run.

## Usage

### 1. Prepare seed post IDs

Create the file configured in `PATHS["history_item_ids_file"]` (default: `data/new_history_item_ids.txt`) with one Doubao `creation_id` per line.

### 2. Run the crawler

```bash
python doubaoSpider_crawler.py
```

The crawler will:
- Load already-crawled post and user IDs.
- Spawn one worker per cookie entry.
- For each post: fetch details, comments, replies; save raw JSON; extract new user IDs; then crawl those users' profiles.

### 3. (Optional) Download media

After extracting media URLs into `data/to_download_url_partial.json`:

```bash
python doubaoSpider_media_downloader.py
```

## Directory Layout (after running)

```
doubaoSpider/
├── config.py                 # Private credentials (ignored by Git)
├── config.example.py         # Template for new users
├── doubaoSpider_crawler.py
├── doubaoSpider_media_downloader.py
├── processor_video.py
├── settings.py
├── requirements.txt
├── README.md
├── logs/                     # Log files
└── data/
    ├── new_history_item_ids.txt
    ├── creation_raw/         # Raw post JSON
    ├── comment_list_raw/     # Raw comment JSON
    ├── subcomment_list_raw/  # Raw reply JSON
    ├── author_info/          # User profile JSON
    ├── images/               # Downloaded images/videos
    ├── recommend_items_pool.txt
    └── users_crawled.txt
```

## Disclaimer

This tool is provided for **research and educational purposes only**. Users are responsible for complying with Doubao's Terms of Service and applicable laws. The author does not endorse or encourage unauthorized data collection.

## License

MIT
