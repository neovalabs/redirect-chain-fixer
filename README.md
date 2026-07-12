<h1 align="center">redirect-chain-fixer</h1>

<p align="center">
  <strong>Find redirect chains and loops — and get the exact .htaccess/nginx rule that collapses each one.</strong>
</p>

<p align="center">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-black">
</p>

---

Redirect chains (A→B→C) waste crawl budget, add latency to every visit, and leak link equity at each hop. Every SEO crawler will *find* them for you — then leave you to write the fixes. This tool does the tedious part: for every chain it emits the **ready-to-paste rule** (`.htaccess` or nginx) that collapses it start→final.

It traces hop by hop without following blindly, so it also catches **redirect loops** that make crawlers abandon URLs entirely.

No API keys. No dependencies — just Python.

## Usage

```bash
# one-off URLs
python3 redirect_chain_fixer.py http://example.com/old-page

# a list
python3 redirect_chain_fixer.py --file urls.txt

# your whole sitemap (follows sitemap-index nesting)
python3 redirect_chain_fixer.py --sitemap https://example.com/sitemap.xml

# nginx output / machine-readable
python3 redirect_chain_fixer.py --file urls.txt --format nginx --json
```

```
  ⛓ 2 hops  http://example.com/old
      301 → http://example.com/mid
      302 → http://example.com/final
      200  (final)
      fix: Redirect 301 /old http://example.com/final

  ∞ LOOP  http://example.com/a
      301 → http://example.com/b
      302 → http://example.com/a
      redirect loop — break it server-side; crawlers abandon loops

All collapse rules (htaccess) — paste into your config:
  Redirect 301 /old http://example.com/final
```

## What it flags

| Result | Meaning |
|---|---|
| ✓ direct | 200 with no redirect — nothing to do |
| → 1 hop | single permanent redirect — fine for moved content |
| ⛓ N hops | chain — collapse it with the emitted rule |
| ∞ LOOP | redirect loop — crawlers give up; fix immediately |

Exit code is non-zero when chains or loops are found, so it slots straight into CI or a cron job.

Born from a real cleanup: 27,800 redirect chains on one site, caused by years of stacked migrations. The report was easy — the rules were the work. Hence this tool.

## License

MIT © [SEO Pro Check](https://seoprocheck.com) · built by [@seoprocheck](https://github.com/seoprocheck).
