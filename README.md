<h1 align="center">redirect-chain-fixer</h1>

<p align="center">
  <strong>Finds redirect chains and loops and writes the .htaccess or nginx rule for each chain.</strong>
</p>

<p align="center">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black">
</p>

The input is URLs on the command line, a text file of URLs or a sitemap. It follows each URL one hop at a time and reports the status codes. For every chain of two or more redirects it prints a rule that sends the start URL straight to the final one.

No API keys and no dependencies, just Python.

## Usage

```bash
# one-off URLs
python3 redirect_chain_fixer.py http://example.com/old-page

# a list
python3 redirect_chain_fixer.py --file urls.txt

# a whole sitemap (follows a sitemap index one level down)
python3 redirect_chain_fixer.py --sitemap https://example.com/sitemap.xml

# nginx output / machine-readable
python3 redirect_chain_fixer.py --file urls.txt --format nginx --json
```

```
Redirect Chain Report  2 URL(s)
======================================================================
  ⛓ 2 hops  http://example.com/old
      301 → http://example.com/mid
      302 → http://example.com/final
      200  (final)
      fix: Redirect 301 /old http://example.com/final
  ∞ LOOP  http://example.com/a
      301 → http://example.com/b
      302 → http://example.com/a
      redirect loop, fix it on the server
----------------------------------------------------------------------
  2 chain(s)/loop(s) found in 2 URL(s)

All collapse rules (htaccess), to paste into your config:
  Redirect 301 /old http://example.com/final
```

## What it flags

| Result | Meaning |
|---|---|
| ✓ direct | No redirect |
| → 1 hop | One redirect (any 3xx) |
| ⛓ N hops | Chain, with a rule to collapse it |
| ∞ LOOP | Redirect loop, fix it on the server |

The exit code is 1 when chains or loops are found and 2 if the sitemap can't be read, so it works in CI or a cron job. `--max-hops` defaults to 10 and `--timeout` to 12 seconds.

## Check the rules before you use them

- Every rule is a 301, even if a hop in the chain was a 302.
- The rule matches the start URL's path only. The host and query string are dropped.
- Apache's `Redirect` matches by prefix, so a rule for `/old` also catches `/old/page`.
- The final URL can be a 404 or another error. Check its status in the report.
- A chain longer than `--max-hops` is cut off, and the rule then points partway down the chain.

## License

MIT license. Made by [Neova Labs](https://neovalabs.net), first published by [SEO ProCheck](https://seoprocheck.com).
