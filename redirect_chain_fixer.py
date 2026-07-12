#!/usr/bin/env python3
"""
redirect-chain-fixer — find redirect chains & loops, output ready-to-paste fixes.

Redirect chains (A→B→C→…) waste crawl budget, add latency, and leak link
equity at every hop. Finding them is easy; *fixing* them is tedious — so this
tool doesn't stop at a report: for every chain it emits the exact
**.htaccess or nginx rule** that collapses the chain start→final.

Input: URLs as arguments, a file of URLs (one per line), or a sitemap URL
(the tool checks every URL listed in it).

Zero dependencies. Standard library only.

Usage:
    python3 redirect_chain_fixer.py http://example.com/old-page
    python3 redirect_chain_fixer.py --file urls.txt --format nginx
    python3 redirect_chain_fixer.py --sitemap https://example.com/sitemap.xml
    python3 redirect_chain_fixer.py --file urls.txt --json

MIT License. https://github.com/seoprocheck/redirect-chain-fixer
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from urllib.parse import urlparse, urljoin
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

__version__ = "1.0.0"
UA = f"redirect-chain-fixer/{__version__} (+https://github.com/seoprocheck/redirect-chain-fixer)"


def head_status(url: str, timeout: int) -> tuple[int, str | None]:
    """Return (status, location) WITHOUT following the redirect."""
    class NoRedirect(HTTPError):
        pass

    req = Request(url, method="GET", headers={"User-Agent": UA})
    import urllib.request as ur

    class Handler(ur.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None  # refuse to follow — we want each hop

    opener = ur.build_opener(Handler)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, None
    except HTTPError as e:
        loc = e.headers.get("Location")
        return e.code, urljoin(url, loc) if loc else None
    except URLError as e:
        raise RuntimeError(str(e.reason))


def trace(url: str, max_hops: int, timeout: int) -> dict:
    hops, seen = [], set()
    cur = url
    loop = False
    error = None
    while len(hops) < max_hops:
        if cur in seen:
            loop = True
            break
        seen.add(cur)
        try:
            status, loc = head_status(cur, timeout)
        except RuntimeError as e:
            error = str(e)
            break
        hops.append({"url": cur, "status": status, "location": loc})
        if 300 <= status < 400 and loc:
            cur = loc
        else:
            break
    redirects = sum(1 for h in hops if 300 <= h["status"] < 400)
    final = hops[-1] if hops else None
    return {
        "start": url,
        "hops": hops,
        "redirect_count": redirects,
        "loop": loop,
        "truncated": len(hops) >= max_hops,
        "error": error,
        "final_url": final["url"] if final and not final["location"] else (final["location"] if final else None),
        "final_status": final["status"] if final else None,
    }


def fix_rule(result: dict, fmt: str) -> str | None:
    """Emit the collapse rule start→final for chains of 2+ redirects."""
    if result["redirect_count"] < 2 or result["loop"] or not result["final_url"]:
        return None
    start, final = result["start"], result["final_url"]
    try:
        sp = urlparse(start).path or "/"
    except ValueError:
        return None
    if fmt == "nginx":
        return f"rewrite ^{re.escape(sp)}$ {final} permanent;"
    return f"Redirect 301 {sp} {final}"


def read_sitemap(url: str, timeout: int) -> list[str]:
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=timeout) as resp:
        xml = resp.read().decode("utf-8", errors="replace")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
    if "<sitemapindex" in xml.lower():  # one level of nesting
        pages = []
        for child in locs:
            try:
                req2 = Request(child, headers={"User-Agent": UA})
                with urlopen(req2, timeout=timeout) as r2:
                    pages += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",
                                        r2.read().decode("utf-8", errors="replace"))
            except (URLError, HTTPError, OSError):
                continue
        return pages
    return locs


class C:
    on = sys.stdout.isatty()
    RED = "\033[31m" if on else ""
    YEL = "\033[33m" if on else ""
    GRN = "\033[32m" if on else ""
    DIM = "\033[2m" if on else ""
    BLD = "\033[1m" if on else ""
    RST = "\033[0m" if on else ""


def print_result(r: dict, fmt: str) -> None:
    n = r["redirect_count"]
    if r["error"] and not r["hops"]:
        print(f"  {C.RED}✗{C.RST} {r['start']}  {C.DIM}unreachable: {r['error']}{C.RST}")
        return
    if r["loop"]:
        badge = f"{C.RED}∞ LOOP{C.RST}"
    elif n == 0:
        badge = f"{C.GRN}✓ direct{C.RST}"
    elif n == 1:
        badge = f"{C.GRN}→ 1 hop{C.RST}"
    else:
        badge = f"{C.YEL}⛓ {n} hops{C.RST}"
    print(f"  {badge}  {r['start']}")
    if n or r["loop"]:
        for h in r["hops"]:
            arrow = f" → {h['location']}" if h["location"] else "  (final)"
            print(f"      {C.DIM}{h['status']}{arrow}{C.RST}")
    rule = fix_rule(r, fmt)
    if rule:
        print(f"      {C.BLD}fix:{C.RST} {rule}")
    if r["loop"]:
        print(f"      {C.RED}redirect loop — break it server-side; crawlers abandon loops{C.RST}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="redirect-chain-fixer",
                                description="Find redirect chains/loops and emit ready-to-paste collapse rules.")
    p.add_argument("urls", nargs="*", help="URL(s) to trace")
    p.add_argument("--file", help="file with one URL per line")
    p.add_argument("--sitemap", help="check every URL in this sitemap")
    p.add_argument("--format", choices=["htaccess", "nginx"], default="htaccess")
    p.add_argument("--max-hops", type=int, default=10)
    p.add_argument("--timeout", type=int, default=12)
    p.add_argument("--json", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    urls = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            urls += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if args.sitemap:
        try:
            urls += read_sitemap(args.sitemap, args.timeout)
        except (URLError, HTTPError, OSError) as e:
            print(f"error: could not read sitemap: {e}", file=sys.stderr)
            return 2
    urls = [u if u.startswith(("http://", "https://")) else "https://" + u for u in urls]
    if not urls:
        p.error("no URLs — pass URLs, --file, or --sitemap")

    results = [trace(u, args.max_hops, args.timeout) for u in urls]
    chains = [r for r in results if r["redirect_count"] >= 2 or r["loop"]]

    if args.json:
        for r in results:
            r["fix"] = fix_rule(r, args.format)
        print(json.dumps({"checked": len(results), "chains": len(chains), "results": results}, indent=2))
    else:
        print(f"\n{C.BLD}Redirect Chain Report{C.RST}  {C.DIM}{len(urls)} URL(s){C.RST}")
        print("=" * 70)
        for r in results:
            print_result(r, args.format)
        rules = [fix_rule(r, args.format) for r in results]
        rules = [x for x in rules if x]
        print("-" * 70)
        print(f"  {len(chains)} chain(s)/loop(s) found in {len(results)} URL(s)")
        if rules:
            print(f"\n{C.BLD}All collapse rules ({args.format}) — paste into your config:{C.RST}")
            for x in rules:
                print(f"  {x}")
        print()
    return 1 if chains else 0


if __name__ == "__main__":
    raise SystemExit(main())
