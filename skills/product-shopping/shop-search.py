#!/usr/bin/env python3
"""Search live shop listings without an MCP server. Stdlib only.

  shop-search.py "hanging ab straps" [--country SG] [--limit 8] [--store gymsportz.sg]

Sources: Shopify's Global Catalog (every Shopify shop, or one shop with --store) and BuyWhere
(a multi-retailer index, prices can be stale). Both need no login or key.

  shop-search.py "ab straps" --zh "健腹吊带" --marketplaces shopee,taobao,pdd

Marketplaces run through Apify and spend its credit (a few US cents a search, capped per run).
The token comes from $APIFY_TOKEN or the macOS Keychain item "apify-api-token".
Results are leads: open the page before quoting.
"""
import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

PROFILE = "https://shopify.dev/ucp/agent-profiles/examples/2026-08-25/valid-with-capabilities.json"
MARKETPLACES = ("shopee", "taobao", "pdd")
APIFY_SECONDS = 90
APIFY_MAX_USD = 0.10
ZERO_DECIMAL = {"JPY", "KRW", "VND", "CLP", "ISK", "UGX", "XAF", "XOF", "PYG"}


def fetch(url, body=None, token=None, timeout=30):
    headers = {"Accept": "application/json, text/event-stream", "User-Agent": "shop-search/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout) as res:
        return json.load(res)


def shopify(query, country, limit, store):
    catalog = {"query": query, "context": {"address_country": country}, "pagination": {"limit": limit}}
    if not store:
        catalog["filters"] = {"ships_to": {"country": country}}
    args = {"meta": {"ucp-agent": {"profile": PROFILE}}, "catalog": catalog}
    reply = fetch(f"https://{store or 'catalog.shopify.com'}/api/ucp/mcp",
                  {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "search_catalog", "arguments": args}})
    if "error" in reply:
        raise RuntimeError(reply["error"].get("message", "unknown error"))
    result = reply["result"]
    if result.get("isError"):
        raise RuntimeError(json.dumps(result)[:300])
    found = result.get("structuredContent") or json.loads(result["content"][0]["text"])
    for item in found.get("products", []):
        low = item["price_range"]["min"]
        amount = low["amount"] / (1 if low["currency"] in ZERO_DECIMAL else 100)
        variant = (item.get("variants") or [{}])[0]
        url = (variant.get("url") or item.get("url") or "").split("&_gsid")[0]
        shop = (variant.get("seller") or {}).get("name") or store or urllib.parse.urlsplit(url).netloc
        yield low["currency"], amount, item["title"], shop, "live", url


def buywhere(query, country, limit):
    params = urllib.parse.urlencode({"q": query, "deliver_to": country, "limit": limit})
    for item in fetch(f"https://api.buywhere.ai/v1/products/search?{params}").get("data", []):
        price = item.get("price") or {}
        if price.get("amount") is not None:
            yield (price["currency"], float(price["amount"]), item["title"],
                   item.get("merchant") or "?", (item.get("updated_at") or "?")[:10], item["url"].split("/ref=")[0])


def apify(actor, body):
    token = os.environ.get("APIFY_TOKEN")
    if not token and sys.platform == "darwin":
        token = subprocess.run(["security", "find-generic-password", "-s", "apify-api-token", "-w"],
                               capture_output=True, text=True).stdout.strip()
    if not token:
        raise RuntimeError("no Apify token: set APIFY_TOKEN or the Keychain item apify-api-token")
    url = (f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
           f"?timeout={APIFY_SECONDS}&maxTotalChargeUsd={APIFY_MAX_USD}")
    try:
        return fetch(url, body, token, APIFY_SECONDS + 15)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Apify HTTP {e.code}: {e.read().decode(errors='replace')[:300]}") from None


def shopee(query, country, limit):
    for item in apify("cliqtomedia~shopee-scraper", {"country": country.lower(), "mode": "search",
                                                    "keywords": [query], "maxItems": limit}):
        if item.get("price") is not None:
            top = item.get("priceMax")
            span = f" (options up to {top:.2f})" if top and top > item["price"] else ""
            where = f" ({item['location']})" if item.get("location") else ""
            yield (item["currency"], item["price"], item["name"], (item.get("shopName") or "?") + where,
                   "live" + span, item["url"])


def taobao(query, limit):
    for item in apify("tortuga~taobao-scraper", {"searchTerms": [query], "maxItems": limit, "deepScan": False}):
        if item.get("price") is not None:
            yield "CNY", float(item["price"]), item["title"], item.get("shopName") or "?", "live", item["url"]


def pdd(query, limit):
    for item in apify("automation-lab~pinduoduo-products-scraper",
                      {"searchQueries": [query], "maxItems": limit, "maxItemsPerSource": limit}):
        price = item.get("groupPriceCny") or item.get("wholesalePriceCny")
        if price is not None:
            note = f"live, wholesale listing, min {item.get('minOrderQuantity') or '?'}, {item.get('salesText') or '?'} sold"
            yield "CNY", float(price), item["title"], item.get("shopName") or "?", note, item["mobileUrl"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--country", default="SG", type=str.upper)
    ap.add_argument("--limit", default=8, type=int)
    ap.add_argument("--store", help="one Shopify shop's domain, e.g. gymsportz.sg")
    ap.add_argument("--marketplaces", default="", help="comma list of shopee, taobao, pdd; spends Apify credit")
    ap.add_argument("--zh", help="Chinese search words, required for taobao and pdd")
    a = ap.parse_args()
    wanted = [m.strip() for m in a.marketplaces.split(",") if m.strip()]
    if set(wanted) - set(MARKETPLACES):
        ap.error(f"--marketplaces takes {', '.join(MARKETPLACES)}")
    if {"taobao", "pdd"} & set(wanted) and not a.zh:
        ap.error("taobao and pdd need --zh with Chinese search words")
    sources = [("Shopify", lambda: shopify(a.query, a.country, a.limit, a.store))]
    if not a.store:
        sources.append(("BuyWhere", lambda: buywhere(a.query, a.country, a.limit)))
    market = {"shopee": lambda: shopee(a.query, a.country, a.limit),
              "taobao": lambda: taobao(a.zh, a.limit), "pdd": lambda: pdd(a.zh, a.limit)}
    sources += [(name, market[name]) for name in wanted]
    worked = 0
    with concurrent.futures.ThreadPoolExecutor(len(sources)) as pool:
        jobs = [(name, pool.submit(lambda f=search: list(f()))) for name, search in sources]
        for name, job in jobs:
            print(f"## {name}")
            try:
                rows = job.result()
            except Exception as e:  # one source failing must not hide the others
                print(f"FAILED: {e}")
                continue
            worked += 1
            for cur, amount, title, shop, seen, url in rows:
                print(f"{cur} {amount:.2f} | {title[:80]} | {shop} | {seen} | {url}")
            if not rows:
                print("no results")
    return 0 if worked else 1


if __name__ == "__main__":
    sys.exit(main())
