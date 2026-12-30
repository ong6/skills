#!/usr/bin/env python3
"""Search live shop listings with no login, key or MCP server. Stdlib only.

  shop-search.py "hanging ab straps" [--country SG] [--limit 8] [--store gymsportz.sg]

Sources: Shopify's Global Catalog (every Shopify shop, or one shop with --store) and BuyWhere
(a multi-retailer index, prices can be stale). Results are leads: open the page before quoting.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request

PROFILE = "https://shopify.dev/ucp/agent-profiles/examples/2026-08-25/valid-with-capabilities.json"
ZERO_DECIMAL = {"JPY", "KRW", "VND", "CLP", "ISK", "UGX", "XAF", "XOF", "PYG"}


def fetch(url, body=None):
    headers = {"Accept": "application/json, text/event-stream", "User-Agent": "shop-search/1.0"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as res:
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--country", default="SG", type=str.upper)
    ap.add_argument("--limit", default=8, type=int)
    ap.add_argument("--store", help="one Shopify shop's domain, e.g. gymsportz.sg")
    a = ap.parse_args()
    sources = [("Shopify", lambda: shopify(a.query, a.country, a.limit, a.store))]
    if not a.store:
        sources.append(("BuyWhere", lambda: buywhere(a.query, a.country, a.limit)))
    worked = 0
    for name, search in sources:
        print(f"## {name}")
        try:
            rows = list(search())
        except Exception as e:  # one source failing must not hide the other
            print(f"FAILED: {e}", file=sys.stderr)
            continue
        worked += 1
        for cur, amount, title, shop, seen, url in rows:
            print(f"{cur} {amount:.2f} | {title[:80]} | {shop} | {seen} | {url}")
        if not rows:
            print("no results")
    return 0 if worked else 1


if __name__ == "__main__":
    sys.exit(main())
