"""Fetch source bytes; retain failures and redirect provenance on discovered document rows."""

from dataclasses import dataclass
import hashlib
import sqlite3
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlparse

import httpx

from . import ledger,robots

RAW_DIR = ledger.DB_PATH.parent / "raw"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 PramaanBot/1.0")
_last_request: dict[str, float] = {}
_lock = threading.Lock()

# A 403 means the plain client was refused, and a real browser usually gets
# through. That rescue costs tens of seconds per page, which is affordable for
# one document and not for a bulk crawl: at a 30% refusal rate it turns a
# 25-minute run into a five-hour one. A caller doing many documents can switch
# it off, record the refusals, and retry only those pages in a second pass.
BROWSER_FALLBACK = True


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
    not_modified: bool = False
    etag: str | None = None
    last_modified: str | None = None
    transferred_bytes: int = 0
    representation_bytes: int | None = None
    saved_bytes: int = 0


def _pace(url: str) -> None:
    host = urlparse(url).netloc.lower()
    with _lock:
        remaining = 0.4 - (time.monotonic() - _last_request.get(host, -1.0))
        if remaining > 0:
            time.sleep(remaining)
        _last_request[host] = time.monotonic()


def _browser(url: str, headers: dict | None = None) -> tuple[str, int, str | None, bytes, dict]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        try:
            context = browser.new_context(user_agent=UA, accept_downloads=True, extra_http_headers=headers or {})
            page = context.new_page()
            # Chromium can abort a top-level conditional 304 before Playwright
            # emits a Response. Read the actual network status, never infer it
            # from ERR_ABORTED (which can also mean a genuine failure).
            network = context.new_cdp_session(page)
            network.send('Network.enable')
            document_requests = {}
            conditional_responses = []
            def requested(event):
                if event.get('type') == 'Document':
                    document_requests[event['requestId']] = event['request']['url']
            def response_extra(event):
                if event.get('statusCode') == 304 and event['requestId'] in document_requests:
                    conditional_responses.append((document_requests[event['requestId']], {k.lower():v for k,v in event.get('headers',{}).items()}))
            network.on('Network.requestWillBeSent', requested)
            network.on('Network.responseReceivedExtraInfo', response_extra)
            downloads = []
            page.on("download", downloads.append)
            # Route all navigations, including redirects, through the politeness gate.
            def route_request(route):
                if route.request.is_navigation_request():
                    try:robots.require(route.request.url)
                    except robots.RobotsDenied:route.abort('blockedbyclient');return
                _pace(route.request.url)
                route.continue_()
            page.route("**/*", route_request)
            navigations = []
            page.on("response", lambda response: navigations.append(response) if response.request.is_navigation_request() and response.frame == page.main_frame else None)
            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except Exception:
                # Downloads abort navigation. Require actual response and bytes.
                page.wait_for_timeout(500)
                if conditional_responses:
                    final_url, response_headers = conditional_responses[-1]
                    return final_url, 304, response_headers.get('content-type'), b'', response_headers
                if navigations and navigations[-1].status == 304:
                    response = navigations[-1]
                    return response.url, 304, response.headers.get('content-type'), b'', response.headers
                if not downloads or not navigations:
                    raise
                response = navigations[-1]
                download = downloads[-1]
                error = download.failure()
                if error:
                    raise RuntimeError(f"Browser download failed: {error}")
                return response.url, response.status, response.headers.get("content-type"), Path(download.path()).read_bytes(), response.headers
            page.wait_for_timeout(4000)
            if navigations:
                response = navigations[-1]
            if response is None:
                raise RuntimeError("Browser navigation returned no HTTP response")
            return response.url, response.status, response.headers.get("content-type"), b'' if response.status == 304 else response.body(), response.headers
        finally:
            browser.close()


def _record(conn: sqlite3.Connection, requested: str, result: FetchResult) -> None:
    checked = ledger.now()
    if result.error:
        old=conn.execute('SELECT * FROM documents WHERE url=?',(requested,)).fetchone()
        if old and old['raw_path']:
            ledger.record_fetch(conn,requested,http_status=old['http_status'],content_hash=old['content_hash'],fetched_at=old['fetched_at'],last_checked=checked,raw_path=old['raw_path'],final_url=old['final_url'],fetch_error=result.error,etag=old['etag'],last_modified=old['last_modified'],last_http_status=result.status,transferred_bytes=result.transferred_bytes,representation_bytes=old['representation_bytes'],saved_bytes=0)
            return
    if result.not_modified:
        old=conn.execute('SELECT * FROM documents WHERE url=?',(requested,)).fetchone()
        ledger.record_fetch(conn,requested,http_status=old['http_status'],content_hash=old['content_hash'],fetched_at=old['fetched_at'],last_checked=checked,raw_path=old['raw_path'],final_url=old['final_url'],fetch_error=None,etag=result.etag or old['etag'],last_modified=result.last_modified or old['last_modified'],last_http_status=304,transferred_bytes=0,representation_bytes=old['representation_bytes'],saved_bytes=result.saved_bytes)
        return
    recorded = ledger.record_fetch(
        conn, requested, http_status=result.status,
        content_hash=ledger.content_hash(result.body) if result.body is not None else None,
        fetched_at=checked if result.body is not None else None,
        last_checked=checked, raw_path=result.raw_path,
        final_url=result.url, fetch_error=result.error,etag=result.etag,last_modified=result.last_modified,last_http_status=result.status,transferred_bytes=result.transferred_bytes,representation_bytes=result.representation_bytes,saved_bytes=result.saved_bytes,
    )
    if not recorded:
        result.error = f"URL was never discovered: {requested}"
        result.body, result.raw_path = None, None
        result.from_cache = False


def _fetch(conn: sqlite3.Connection, url: str, *, force: bool) -> FetchResult:
    result = FetchResult(url, None, None, None, None, False, None)
    try:
        row = conn.execute("SELECT * FROM documents WHERE url=?", (url,)).fetchone()
        if row is None:
            _record(conn, url, result)
            return result
        if not force and row and row["raw_path"] and row["http_status"] and 200 <= row["http_status"] < 300:
            path = Path(row["raw_path"])
            if path.exists():
                body = path.read_bytes()
                content_type = "application/pdf" if body.startswith(b"%PDF-") else "text/html" if path.suffix == ".html" else None
                return FetchResult(row["final_url"] or url, row["http_status"], content_type, body, str(path), True, None)
        try:robots.require(url)
        except robots.RobotsDenied as exc:
            result.error=str(exc)
            conn.execute('CREATE TABLE IF NOT EXISTS robots_exclusions(url TEXT PRIMARY KEY,checked_at TEXT,reason TEXT)')
            conn.execute('INSERT OR REPLACE INTO robots_exclusions VALUES (?,?,?)',(url,ledger.now(),result.error))
            return result
        headers={}
        cached=bool(row['raw_path'] and Path(row['raw_path']).is_file())
        if cached and row['etag']:headers['If-None-Match']=row['etag']
        if cached and row['last_modified']:headers['If-Modified-Since']=row['last_modified']
        with httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True,
                          event_hooks={"request": [lambda request: (robots.require(str(request.url)),_pace(str(request.url)))]}) as client:
            for attempt in range(3):
                try:
                    response = client.get(url,headers=headers)
                    if response.status_code==304 and not cached:response=client.get(url,headers={})
                except (httpx.ConnectError, httpx.TimeoutException):
                    if attempt == 2:
                        raise
                    time.sleep((1, 3)[attempt])
                    continue
                result.url = str(response.url)
                result.status = response.status_code
                result.content_type = response.headers.get("content-type")
                result.etag=response.headers.get('etag');result.last_modified=response.headers.get('last-modified')
                if response.status_code==304:
                    result.not_modified=True;result.raw_path=row['raw_path'];result.from_cache=True
                    result.saved_bytes=row['representation_bytes'] if row['representation_bytes'] is not None else Path(row['raw_path']).stat().st_size
                    _record(conn,url,result);return result
                body = response.content
                result.transferred_bytes=response.num_bytes_downloaded or len(body)
                result.representation_bytes=result.transferred_bytes
                if response.status_code == 403 and not BROWSER_FALLBACK:
                    break
                if response.status_code == 403:
                    result.url, result.status, result.content_type, body, browser_headers = _browser(result.url, headers)
                    result.etag=browser_headers.get('etag');result.last_modified=browser_headers.get('last-modified')
                    if result.status == 304:
                        result.not_modified=True;result.raw_path=row['raw_path'];result.from_cache=True
                        result.saved_bytes=row['representation_bytes'] if row['representation_bytes'] is not None else Path(row['raw_path']).stat().st_size
                        _record(conn,url,result);return result
                    result.transferred_bytes=len(body);result.representation_bytes=len(body)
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
        _record(conn, url, result)
    except Exception as exc:
        result.error = f"{result.error + '; ' if result.error else ''}Ledger write failed: {type(exc).__name__}: {exc}"
        result.body, result.raw_path = None, None
        print(result.error, file=sys.stderr)
    return result


def fetch(url: str, *, force: bool = False,
          conn: sqlite3.Connection | None = None) -> FetchResult:
    """Fetch a discovered URL; optionally share the caller's ledger connection.

    A supplied connection belongs to the caller, including transaction control.
    Undiscovered URLs return an error without network access or insertion.
    """
    if conn is not None:
        return _fetch(conn, url, force=force)
    try:
        connection = ledger.connect()
        try:
            result = _fetch(connection, url, force=force)
            connection.commit()
            return result
        finally:
            connection.close()
    except Exception as exc:
        return FetchResult(url, None, None, None, None, False,
                           f"Ledger access failed: {type(exc).__name__}: {exc}")


def fetch_all(urls: list[str], *, force: bool = False,
              conn: sqlite3.Connection | None = None) -> dict[str, FetchResult]:
    """Fetch sequentially using one connection and one crawl run.

    Counts include cache hits as fetched and undiscovered URLs as failed.
    The caller controls commits when supplying a connection.
    """
    if conn is None:
        connection = ledger.connect()
        try:
            results = fetch_all(urls, force=force, conn=connection)
            connection.commit()
            return results
        finally:
            connection.close()
    log_id = ledger.start_crawl(conn, "fetch")
    results = {}
    fetched = failed = 0
    try:
        for index, url in enumerate(urls, 1):
            result = fetch(url, force=force, conn=conn)
            results[url] = result
            fetched += int(result.error is None)
            failed += int(result.error is not None)
            if index % 25 == 0:
                print(f"Fetched {index}/{len(urls)} URLs", file=sys.stderr)
    finally:
        ledger.finish_crawl(conn, log_id, found=len(urls), fetched=fetched, failed=failed)
    return results
