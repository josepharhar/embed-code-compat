# Compat impact of removing `HTMLEmbedElement` `code` attribute

Proposed change: Remove handling of the non-standard, legacy `code` attribute in `HTMLEmbedElement::ParseAttribute()`. Today in Blink, `<embed code="...">` has an effect only when the element also has a `type` or `src` attribute (required by `HTMLEmbedElement::LayoutObjectIsNeeded()`), is not an image MIME type (`ImageLoader` reads `src` via `Element::ImageSourceURL()`), is not overwritten by a later `src` attribute, and resolves to a Chrome-renderable non-image type (`ObjectContentType::kFrame` or `kExternalPlugin`, e.g. HTML, SVG, PDF, or empty `type=""`). Elements with `code` alone or with dead NPAPI MIME types (such as `application/x-java-applet`) are already no-ops in Chrome.

## What this research did

1. Inspected Blink's `HTMLEmbedElement` and `HTMLPlugInElement` implementation to identify the exact preconditions for `code` to load a URL, and confirmed that every such load fires Blink UseCounter `PluginElementLoadedDocument` (`3046`) or `PluginElementLoadedExternal` (`3048`).
2. Queried all 11,210,060<!--crawl.desktop.root_pages--> desktop and 14,553,682<!--crawl.mobile.root_pages--> mobile root pages in the 2026-12-01 HTTP Archive crawl (`crawl.pages`) for `<embed>` DOM presence (`custom_metrics.element_count.embed`) and UseCounters `3046`/`3048`.
3. Scanned HTML and JavaScript response bodies in `sample_data.requests_10k` (2026-12-01) for static `<embed ... code=...>` markup and dynamic JS `setAttribute("code", ...)` calls alongside `embed`, finding 21<!--q2.matching_requests--> matching requests across 11<!--q2.distinct_bodies--> distinct script bodies (0<!--lit--> HTML matches).
4. Scanned all top-1M (`rank <= 1,000,000`) root-page HTML response bodies in the 2026-12-01 crawl — 639,942<!--crawl.desktop.top1m_root_pages--> desktop and 749,575<!--crawl.mobile.top1m_root_pages--> mobile pages — for `<embed ... code=...>` tags, finding 1<!--q3a_desktop_top1m.matching_pages--> desktop page and 0<!--q3b_mobile_top1m.matching_pages--> mobile pages.
5. Parsed and manually reviewed every matching HTML tag and JS body to separate active Chrome-renderable usage from dead Java applets and unrelated `setAttribute("code", ...)` calls.

## Summary

**Verdict: Safe to remove without waiting for a UseCounter** (optionally behind a `RuntimeEnabledFeature` killswitch as a low-cost safety net).

- **Active `<embed code>` usage found: 0<!--q3a_desktop_top1m.active_pages--> desktop and 0<!--q3b_mobile_top1m.active_pages--> mobile pages** across all top-1M root HTML pages in 2026-12-01, and **0<!--q2.active_bodies--> active bodies** across HTML and JS in `sample_data.requests_10k`.
- **95%<!--lit--> Clopper-Pearson upper bounds on top-1M root pages:** at most 0.00058%<!--q3a_desktop_top1m.active_upper_pct--> of top-1M desktop root pages (0<!--q3a_desktop_top1m.active_pages--> / 639,942<!--crawl.desktop.top1m_root_pages-->) and 0.00049%<!--q3b_mobile_top1m.active_upper_pct--> of top-1M mobile root pages (0<!--q3b_mobile_top1m.active_pages--> / 749,575<!--crawl.mobile.top1m_root_pages-->) — both below Blink's typical 0.001%<!--lit--> deprecation threshold.
- **What every match actually was:**
  - The single top-1M desktop HTML match (`gc.ucc.edu.co`, rank `1000000`) is a legacy Stellent Java applet (`type="application/x-java-applet;version=1.4"`), already non-functional in Chrome.
  - All 4<!--q2.dead_java_applet_bodies--> distinct JS bodies in `sample_data.requests_10k` that build `<embed ... code=...>` strings (`Ndsprocessor.js` Infosys `SignApplet` and `cdn.classlink.com/init.js` `PlatformCheck.class`) also specify `application/x-java-applet`, already non-functional in Chrome.
  - All 7<!--q2.unrelated_setattr_bodies--> distinct JS bodies matching `setAttribute("code", ...)` + `embed` target non-`<embed>` objects (OpenTelemetry `apiTracerSpan`, CKEditor 5<!--lit--> model writer, Rai video player `<_error>` node, search input, custom widget).
- **Precondition ceiling across the entire crawl:** Even `<embed>` in general (with any attribute) appears on only 0.1200%<!--crawl.desktop.pages_with_embed_pct--> of all desktop root pages (13,450<!--crawl.desktop.pages_with_embed--> / 11,210,060<!--crawl.desktop.root_pages-->) and 0.1105%<!--crawl.mobile.pages_with_embed_pct--> of all mobile root pages (16,086<!--crawl.mobile.pages_with_embed--> / 14,553,682<!--crawl.mobile.root_pages-->). Pages with both `<embed>` in the DOM and UseCounter `3046` or `3048` account for just 0.0594%<!--crawl.desktop.embed_and_doc_or_ext_pct--> (desktop, 6,655<!--crawl.desktop.embed_and_doc_or_ext--> pages) and 0.0629%<!--crawl.mobile.embed_and_doc_or_ext_pct--> (mobile, 9,160<!--crawl.mobile.embed_and_doc_or_ext--> pages).

No live browser A/A2/B comparison was run because 0<!--q3a_desktop_top1m.active_pages--> potentially active pages were found to compare.

## How much the data can tell

The data answers the shipping question with high confidence for the public web:

- **Coverage:** Queries covered 100%<!--lit--> of top-1M (`rank <= 1,000,000`) desktop and mobile root-page HTML responses in 2026-12-01, 100%<!--lit--> of all 25.8M<!--lit--> root pages for `<embed>` + UseCounters `3046`/`3048`, and 100%<!--lit--> of HTML + JS responses in `sample_data.requests_10k`.
- **What a wider crawl scan would take:** Extending the HTML `response_body` scan to the `rank > 1,000,000` long tail would process an estimated 3.74<!--crawl.tail_desktop_est.tib--> TiB (desktop) and 5.10<!--crawl.tail_mobile_est.tib--> TiB (mobile).
- **What the crawl cannot see:** Behind-login pages, enterprise/intranet apps, deep non-root pages beyond `sample_data.requests_10k`, and JS-injected `setAttribute("code", ...)` outside `sample_data.requests_10k` (note that `code` is not exposed in `HTMLEmbedElement` WebIDL, so JS must use `setAttribute` or `innerHTML` alongside `type` or `src`, and no other browser engine supports `<embed code>`).
- **Is a UseCounter necessary?** No. Because `code` is a non-standard legacy attribute, unsupported by other browsers, missing from WebIDL, and completely unused for renderable content across 1.39M<!--lit--> top-1M pages and top-10k JS, waiting a milestone for a UseCounter is unnecessary. If extra caution for unseen enterprise/intranet apps is desired, gating the removal behind a `RuntimeEnabledFeature` killswitch (enabled by default) provides an instant rollback.

## Scope

- **Crawl date & clients:** 2026-12-01 HTTP Archive (`crawl.pages`, `crawl.requests`, and `sample_data.requests_10k`), both `desktop` and `mobile` (`is_root_page = TRUE` for `crawl.*`).
- **Decision makers:** Blink DOM/HTML owners.
- **Strata:** Full `rank <= 1,000,000` for HTML `response_body` scans (chosen via BigQuery clustering on `rank` to cover all top-1M sites cheaply while staying well within budget); all ranks for `crawl.pages` UseCounter/DOM counts; top-10k HTML + JS via `sample_data.requests_10k`.
- **Live comparison:** Triggered only if crawl scans found potentially active `<embed code>` pages (none found).

## 1. HTTP Archive

All queries target the 2026-12-01 crawl and are saved under `queries/`:

- `queries/q1_pages_counts.sql` → `queries/q1_pages_counts.json`: counts root pages by `client` and `rank` with `custom_metrics.element_count.embed > 0` and Blink UseCounters `PluginElementLoadedDocument` (`3046`, incremented in `HTMLPlugInElement::RequestObject`) and `PluginElementLoadedExternal` (`3048`, same function).
- `queries/q2_sample_10k.sql` → `queries/q2_sample_10k.json`: scans `sample_data.requests_10k` (`type IN ('html', 'script')`) for `<embed ... code=...>` tags or `setAttribute('code', ...)` in scripts mentioning `embed`.
- `queries/q3a_desktop_top1m_html.sql` → `queries/q3a_desktop_top1m_html.json`: scans all desktop root HTML responses with `rank <= 1,000,000` for `<embed ... code=...>`.
- `queries/q3b_mobile_top1m_html.sql` → `queries/q3b_mobile_top1m_html.json`: same scan for mobile root HTML responses with `rank <= 1,000,000`.

| Metric (2026-12-01 root pages) | desktop | mobile |
|---|---|---|
| Total root pages crawled (all ranks) | 11,210,060<!--crawl.desktop.root_pages--> | 14,553,682<!--crawl.mobile.root_pages--> |
| Pages with `<embed>` in DOM | 13,450<!--crawl.desktop.pages_with_embed--> (0.1200%<!--crawl.desktop.pages_with_embed_pct-->) | 16,086<!--crawl.mobile.pages_with_embed--> (0.1105%<!--crawl.mobile.pages_with_embed_pct-->) |
| Pages hitting `PluginElementLoadedDocument` (`3046`) | 23,628<!--crawl.desktop.pages_with_3046--> | 27,759<!--crawl.mobile.pages_with_3046--> |
| Pages hitting `PluginElementLoadedExternal` (`3048`) | 3,128<!--crawl.desktop.pages_with_3048--> | 3,553<!--crawl.mobile.pages_with_3048--> |
| Pages with `<embed>` AND (`3046` or `3048`) | 6,655<!--crawl.desktop.embed_and_doc_or_ext--> (0.0594%<!--crawl.desktop.embed_and_doc_or_ext_pct-->) | 9,160<!--crawl.mobile.embed_and_doc_or_ext--> (0.0629%<!--crawl.mobile.embed_and_doc_or_ext_pct-->) |
| Top-1M root pages (`rank <= 1,000,000`) | 639,942<!--crawl.desktop.top1m_root_pages--> | 749,575<!--crawl.mobile.top1m_root_pages--> |
| Top-1M pages with `<embed>` in DOM | 429<!--crawl.desktop.top1m_embed--> | 385<!--crawl.mobile.top1m_embed--> |
| Top-1M pages with `<embed>` AND (`3046` or `3048`) | 172<!--crawl.desktop.top1m_embed_and_doc_or_ext--> | 144<!--crawl.mobile.top1m_embed_and_doc_or_ext--> |
| Top-1M HTML pages matching `<embed ... code=...>` | 1<!--q3a_desktop_top1m.matching_pages--> (dead Java applet) | 0<!--q3b_mobile_top1m.matching_pages--> |
| Top-1M HTML pages with potentially active `<embed code>` | 0<!--q3a_desktop_top1m.active_pages--> (≤ 0.00058%<!--q3a_desktop_top1m.active_upper_pct-->) | 0<!--q3b_mobile_top1m.active_pages--> (≤ 0.00049%<!--q3b_mobile_top1m.active_upper_pct-->) |

`sample_data.requests_10k` (HTML + JS, 2026-12-01): 21<!--q2.matching_requests--> matching requests across 11<!--q2.distinct_bodies--> distinct script bodies (0<!--lit--> HTML matches): 8<!--q2.embed_code_tag_rows--> requests (4<!--q2.dead_java_applet_bodies--> distinct JS bodies) constructing dead `application/x-java-applet` `<embed code>` tags, and 13<!--q2.js_setattr_code_rows--> requests (7<!--q2.unrelated_setattr_bodies--> distinct JS bodies) calling `setAttribute("code", ...)` on non-`<embed>` targets. 0<!--q2.active_bodies--> potentially active `<embed code>` bodies.

## Query bytes

All on the 2026-12-01 crawl, run on 2026-12-18:

| Query | Bytes processed (TiB) |
|---|---|
| `queries/q1_pages_counts.sql` | 0.1057<!--queries.q1.tib--> |
| `queries/q2_sample_10k.sql` | 0.1248<!--queries.q2.tib--> |
| `queries/q3a_desktop_top1m_html.sql` | 0.5163<!--queries.q3a.tib--> |
| `queries/q3b_mobile_top1m_html.sql` | 0.7995<!--queries.q3b.tib--> |
| **Total** | **1.5463<!--queries.total.tib-->** |

## Reproduce

This run was done with version 0.49.0 (36bbfbe) of the [`httparchive` skill](https://github.com/zcorpan-ai/web-platform-skills/blob/main/docs/httparchive.md). The steps below are standalone and rerun the same analysis without the skill.

```sh
bq query --use_legacy_sql=false --format=json --max_rows=1000 < queries/q1_pages_counts.sql > queries/q1_pages_counts.json
bq query --use_legacy_sql=false --format=json --max_rows=1000 < queries/q2_sample_10k.sql > queries/q2_sample_10k.json
bq query --use_legacy_sql=false --format=json --max_rows=10000 < queries/q3a_desktop_top1m_html.sql > queries/q3a_desktop_top1m_html.json
bq query --use_legacy_sql=false --format=json --max_rows=10000 < queries/q3b_mobile_top1m_html.sql > queries/q3b_mobile_top1m_html.json
python3 analyze_crawl.py
python3 facts.py check README.md
```

## License

MIT, see [LICENSE](LICENSE), for the scripts, analysis and text written for this research. Content from the crawl and the live web (`queries/`, `crawl/`, screenshots, page snippets) and third-party code (`vendor/`) belongs to its owners and isn't covered.
