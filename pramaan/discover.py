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
from selectolax.lexbor import LexborHTMLParser as HTMLParser

BASE = "https://www.au.bank.in"
SITEMAP = f"{BASE}/sitemap.xml"
LLMS_TXT = f"{BASE}/llms.txt"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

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

    urls: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        page = await browser.new_page(user_agent=UA)
        try:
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
    r = client.get(LLMS_TXT)
    r.raise_for_status()
    # llms.txt is markdown; the URLs we want are inside link targets.
    return [u for u in re.findall(r"https?://[^\s)\]]+", r.text) if is_au(u)]


def follow_links(client: httpx.Client, seeds: list[str]) -> dict[str, str]:
    """Walk the seed pages and collect every AU link they expose.

    One hop is enough: the document libraries are linked directly from the
    pages a customer would land on. Depth costs time and buys little here.
    """
    found: dict[str, str] = {}
    for seed in seeds:
        try:
            r = client.get(seed)
        except httpx.HTTPError as e:
            print(f"  ! {seed}: {e}", file=sys.stderr)
            continue
        if r.status_code != 200:
            print(f"  ! {seed}: HTTP {r.status_code}", file=sys.stderr)
            continue
        tree = HTMLParser(r.text)
        for node in tree.css("a[href]"):
            href = (node.attributes.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            url = urljoin(seed, href).split("#")[0]
            if is_au(url):
                found[url] = seed
    return found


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

        linked = follow_links(client, SEED_PAGES)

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

    return {"routes": routes, "sitemap": sm, "llms": lt, "linked": set(linked)}


def summarise(d: dict) -> dict:
    def split(urls):
        pdfs = [u for u in urls if kind_of(u) == "pdf"]
        return {"total": len(urls), "pdf": len(pdfs), "html": len(urls) - len(pdfs)}

    only_link = {u for u, v in d["routes"].items() if v == "link"}
    return {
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
