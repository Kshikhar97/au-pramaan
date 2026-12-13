"""Fetch source bytes; retain failures and redirect provenance in the ledger log."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlparse

import httpx

from . import ledger

RAW_DIR = ledger.DB_PATH.parent / "raw"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
_last_request: dict[str, float] = {}
_lock = threading.Lock()


@dataclass
class FetchResult:
    """A final URL and HTTP outcome; failed fetches never contain usable bytes."""

    url: str
    status: int | None
    content_type: str | None
    body: bytes | None
    raw_path: str | None
    from_cache: bool
    error: str | None


def _pace(url: str) -> None:
    host = urlparse(url).netloc.lower()
    with _lock:
        remaining = 0.4 - (time.monotonic() - _last_request.get(host, -1.0))
        if remaining > 0:
            time.sleep(remaining)
        _last_request[host] = time.monotonic()


def _browser(url: str) -> tuple[str, int, str | None, bytes]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        try:
            context = browser.new_context(user_agent=UA, accept_downloads=True)
            page = context.new_page()
            # Route all navigations, including redirects, through the politeness gate.
            def route_request(route):
                _pace(route.request.url)
                route.continue_()
            page.route("**/*", route_request)
            navigations = []
            page.on("response", lambda response: navigations.append(response) if response.request.is_navigation_request() and response.frame == page.main_frame else None)
            response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)
            if navigations:
                response = navigations[-1]
            if response is None:
                raise RuntimeError("Browser navigation returned no HTTP response")
            return response.url, response.status, response.headers.get("content-type"), response.body()
        finally:
            browser.close()


def _record(requested: str, result: FetchResult) -> None:
    conn = ledger.connect()
    try:
        checked = ledger.now()
        kind = "pdf" if (result.content_type or "").split(";")[0].strip().lower() == "application/pdf" or urlparse(result.url).path.lower().endswith(".pdf") else "html"
        for url in dict.fromkeys((requested, result.url)):
            ledger.upsert_document(
                conn, url, kind, "link", http_status=result.status,
                content_hash=ledger.content_hash(result.body) if result.body is not None else None,
                fetched_at=checked if result.body is not None else None,
                last_checked=checked, raw_path=result.raw_path,
            )
            if result.error:
                # upsert uses COALESCE: explicitly invalidate stale successful bytes.
                conn.execute("UPDATE documents SET http_status=?, content_hash=NULL, raw_path=NULL, fetched_at=NULL WHERE url=?", (result.status, url))
        conn.execute(
            "INSERT INTO crawl_log (started_at, finished_at, fetched, failed, note) VALUES (?, ?, ?, ?, ?)",
            (checked, checked, int(result.error is None), int(result.error is not None),
             json.dumps({"requested_url": requested, "final_url": result.url,
                         "status": result.status, "content_type": result.content_type,
                         "error": result.error})),
        )
        conn.commit()
    finally:
        conn.close()


def fetch(url: str, *, force: bool = False) -> FetchResult:
    """Fetch and cache a URL, returning and logging HTTP, network or storage failures.

    Redirects and errors use crawl_log.note because the provided documents schema
    has no corresponding columns. Explicit fetches are attributed to link discovery.
    """
    result = FetchResult(url, None, None, None, None, False, None)
    try:
        conn = ledger.connect()
        try:
            row = conn.execute("SELECT * FROM documents WHERE url=?", (url,)).fetchone()
            note = conn.execute("SELECT note FROM crawl_log WHERE CASE WHEN json_valid(note) THEN json_extract(note, '$.requested_url') END=? ORDER BY id DESC LIMIT 1", (url,)).fetchone()
        finally:
            conn.close()
        if not force and row and row["raw_path"] and row["http_status"] and 200 <= row["http_status"] < 300:
            path = Path(row["raw_path"])
            if path.exists():
                metadata = json.loads(note["note"]) if note else {}
                return FetchResult(metadata.get("final_url", url), row["http_status"], metadata.get("content_type"), path.read_bytes(), str(path), True, None)
        with httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True,
                          event_hooks={"request": [lambda request: _pace(str(request.url))]}) as client:
            for attempt in range(3):
                try:
                    response = client.get(url)
                except (httpx.ConnectError, httpx.TimeoutException):
                    if attempt == 2:
                        raise
                    time.sleep((1, 3)[attempt])
                    continue
                result.url = str(response.url)
                result.status = response.status_code
                result.content_type = response.headers.get("content-type")
                body = response.content
                if response.status_code == 403:
                    result.url, result.status, result.content_type, body = _browser(result.url)
                    break
                if response.status_code < 500 or attempt == 2:
                    break
                time.sleep((1, 3)[attempt])
        if result.status is None or not 200 <= result.status < 300:
            result.error = f"HTTP {result.status} fetching {result.url}"
        else:
            kind = "pdf" if (result.content_type or "").split(";")[0].strip().lower() == "application/pdf" or body.startswith(b"%PDF-") else "html"
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            path = RAW_DIR / (hashlib.sha256(url.encode()).hexdigest()[:16] + "." + kind)
            path.write_bytes(body)
            result.body, result.raw_path = body, str(path)
    except Exception as exc:
        result.body, result.raw_path = None, None
        result.error = f"{type(exc).__name__}: {exc}"
    try:
        _record(url, result)
    except Exception as exc:
        result.error = f"{result.error + '; ' if result.error else ''}Ledger write failed: {type(exc).__name__}: {exc}"
        result.body, result.raw_path = None, None
        print(result.error, file=sys.stderr)
    return result


def fetch_all(urls: list[str], *, force: bool = False) -> dict[str, FetchResult]:
    """Fetch sequentially, keyed by requested URL, reporting every 25 inputs."""
    results = {}
    for index, url in enumerate(urls, 1):
        results[url] = fetch(url, force=force)
        if index % 25 == 0:
            print(f"Fetched {index}/{len(urls)} URLs", file=sys.stderr)
    return results
