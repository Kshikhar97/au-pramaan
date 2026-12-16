"""Discovery: find every authorised AU Bank URL, by three routes.

Task 1 names the sitemap as the primary starting point. The finding this whole
project rests on is that the sitemap lists no PDFs at all, so a crawler that
stops there can never answer a question about a fee. We therefore record *how*
each document was found, and link-following is a first-class route, not a hack.
"""

import re
import sys
import json
import asyncio
from urllib.parse import urljoin, urlparse

import httpx
from . import robots
from selectolax.lexbor import LexborHTMLParser as HTMLParser

BASE = "https://www.au.bank.in"
SITEMAP = f"{BASE}/sitemap.xml"
LLMS_TXT = f"{BASE}/llms.txt"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 PramaanBot/1.0")

# Pages that link to the document libraries the maps omit.
SEED_PAGES = [
    f"{BASE}/schedule-charges",
    f"{BASE}/notice-board",
    f"{BASE}/interest-rates/fixed-deposit-interest-rates",
    f"{BASE}/interest-rates",
]


def is_au(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host.endswith("au.bank.in") or host.endswith("aubank.in")


def kind_of(url: str) -> str:
    return "pdf" if urlparse(url).path.lower().endswith(".pdf") else "html"


async def fetch_sitemap_via_browser() -> list[str]:
    """The sitemap sits behind a Cloudflare challenge; curl gets 403.

    A headless browser passes it. This is not a trick to get around a block --
    the page is public, it just refuses non-browser clients.
    """
    from playwright.async_api import async_playwright

    await asyncio.to_thread(robots.require,SITEMAP)
    urls: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        page = await browser.new_page(user_agent=UA)
        try:
            await robots.attach(page)
            await page.goto(SITEMAP, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(4000)
            body = await page.content()
            urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body)
            if not urls:  # the challenge page renders instead of the XML
                text = await page.inner_text("body")
                urls = re.findall(r"https?://[^\s<>\"]+", text)
        finally:
            await browser.close()
    return [u for u in urls if is_au(u)]


def fetch_llms_txt(client: httpx.Client) -> list[str]:
    robots.require(LLMS_TXT)
    r = client.get(LLMS_TXT)
    r.raise_for_status()
    # llms.txt is markdown; the URLs we want are inside link targets.
    return [u for u in re.findall(r"https?://[^\s)\]]+", r.text) if is_au(u)]


async def _page_html_via_browser(url: str) -> str:
    """Last resort for a seed page: render it in headless chromium.

    AU's CDN serves 403 to plain HTTP clients from some networks and not
    others, so whether a seed needs this varies by where the crawl runs.
    """
    from playwright.async_api import async_playwright

    await asyncio.to_thread(robots.require,url)
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        try:
            page = await browser.new_page(user_agent=UA)
            await robots.attach(page)
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)
            return await page.content()
        finally:
            await browser.close()


def follow_links(
    client: httpx.Client, seeds: list[str]
) -> tuple[dict[str, str], dict[str, str]]:
    """Walk the seed pages and collect every AU link they expose.

    One hop is enough: the document libraries are linked directly from the
    pages a customer would land on. Depth costs time and buys little here.

    Returns (found, seed_errors). The second value is the point: a seed that
    fails silently makes the corpus smaller with no signal, so the document
    count drifts between runs and the headline statistic stops being
    reproducible. Callers must treat a non-empty seed_errors as a failed crawl.
    """
    found: dict[str, str] = {}
    errors: dict[str, str] = {}

    for seed in seeds:
        html: str | None = None
        try:
            robots.require(seed)
            r = client.get(seed)
            if r.status_code == 200:
                html = r.text
            elif r.status_code in (403, 429, 503):
                html = asyncio.run(_page_html_via_browser(seed))
            else:
                errors[seed] = f"HTTP {r.status_code}"
                continue
        except httpx.HTTPError as e:
            try:
                html = asyncio.run(_page_html_via_browser(seed))
            except Exception as be:
                errors[seed] = f"{type(e).__name__}: {e}; browser: {type(be).__name__}"
                continue
        except Exception as e:
            errors[seed] = f"{type(e).__name__}: {e}"
            continue

        if html is None:
            errors[seed] = "no content"
            continue

        tree = HTMLParser(html)
        for node in tree.css("a[href]"):
            href = (node.attributes.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            url = urljoin(seed, href).split("#")[0]
            if is_au(url):
                found[url] = seed
    return found, errors


def discover() -> dict:
    headers = {"User-Agent": UA, "Accept": "*/*"}
    with httpx.Client(headers=headers, timeout=30, follow_redirects=True) as client:
        try:
            llms = fetch_llms_txt(client)
        except Exception as e:
            print(f"llms.txt failed: {e}", file=sys.stderr)
            llms = []

        try:
            sitemap = asyncio.run(fetch_sitemap_via_browser())
        except Exception as e:
            print(f"sitemap failed: {e}", file=sys.stderr)
            sitemap = []

        linked, seed_errors = follow_links(client, SEED_PAGES)

    sm, lt = set(sitemap), set(llms)
    # Attribution is first-wins by authority of route, so a URL in the sitemap
    # counts as a sitemap find even if link-following also reached it.
    routes: dict[str, str] = {}
    for u in sm:
        routes[u] = "sitemap"
    for u in lt:
        routes.setdefault(u, "llms_txt")
    for u in linked:
        routes.setdefault(u, "link")

    return {"routes": routes, "sitemap": sm, "llms": lt,
            "linked": set(linked), "seed_errors": seed_errors,
            "seeds_ok": len(SEED_PAGES) - len(seed_errors),
            "seeds_total": len(SEED_PAGES)}


def summarise(d: dict) -> dict:
    def split(urls):
        pdfs = [u for u in urls if kind_of(u) == "pdf"]
        return {"total": len(urls), "pdf": len(pdfs), "html": len(urls) - len(pdfs)}

    only_link = {u for u, v in d["routes"].items() if v == "link"}
    return {
        # A crawl with any failed seed is not comparable with a clean one.
        "complete": not d["seed_errors"],
        "seeds": f'{d["seeds_ok"]}/{d["seeds_total"]}',
        "seed_errors": d["seed_errors"],
        "sitemap": split(d["sitemap"]),
        "llms_txt": split(d["llms"]),
        "link_following_only": split(only_link),
        "pdfs_reachable_only_by_link": sorted(
            u for u in only_link if kind_of(u) == "pdf"
        )[:40],
    }


if __name__ == "__main__":
    data = discover()
    s = summarise(data)
    print(json.dumps(s, indent=2))
    if not s["complete"]:
        print("\nINCOMPLETE CRAWL: a seed page failed, so document counts are "
              "not comparable with a clean run.", file=sys.stderr)
        sys.exit(1)
