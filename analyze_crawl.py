#!/usr/bin/env python3
"""Analyze HTTP Archive query outputs for HTMLEmbedElement `code` attribute compat."""
from html.parser import HTMLParser
import json
import math
import os
import re
from urllib.parse import urlparse

import facts


REPO = os.path.dirname(os.path.abspath(__file__))
QUERIES = os.path.join(REPO, 'queries')


class SingleTagParser(HTMLParser):
  def __init__(self):
    super().__init__(convert_charrefs=True)
    self.tags = []

  def handle_starttag(self, tag, attrs):
    self.tags.append((tag.lower(), attrs))


def clopper_pearson_upper(k, n, alpha=0.05):
  """Exact one-sided / two-sided Clopper-Pearson 95% upper bound for k hits in n."""
  if n <= 0:
    return 1.0
  if k == 0:
    return 1.0 - (alpha / 2.0) ** (1.0 / n)
  # Binary search on binomial CDF P(X <= k | n, p) = alpha / 2
  lo, hi = k / n, 1.0
  for _ in range(80):
    mid = (lo + hi) / 2.0
    # Compute sum_{i=0}^k C(n,i) mid^i (1-mid)^(n-i) using log-space
    cdf = 0.0
    for i in range(k + 1):
      log_p = (
          math.lgamma(n + 1)
          - math.lgamma(i + 1)
          - math.lgamma(n - i + 1)
          + i * math.log(mid)
          + (n - i) * math.log(1.0 - mid)
      )
      cdf += math.exp(log_p)
    if cdf > alpha / 2.0:
      lo = mid
    else:
      hi = mid
  return hi


def parse_embed_tag(tag_str):
  p = SingleTagParser()
  p.feed(tag_str)
  for tag, attrs in p.tags:
    if tag == 'embed':
      attr_list = [(k.lower(), v) for k, v in attrs]
      attr_names = [k for k, _ in attr_list]
      attr_map = {}
      for k, v in attr_list:
        attr_map[k] = v  # last wins, matching ParseAttribute order
      has_code = 'code' in attr_names
      has_src = 'src' in attr_names
      has_type = 'type' in attr_names
      code_idx = max((i for i, k in enumerate(attr_names) if k == 'code'), default=-1)
      src_idx = max((i for i, k in enumerate(attr_names) if k == 'src'), default=-1)
      code_val = (attr_map.get('code') or '').strip()
      src_val = (attr_map.get('src') or '').strip()
      type_val = (attr_map.get('type') or '').strip().lower()
      base_type = type_val.split(';', 1)[0].strip()

      # Check Blink's exact conditions for `code` having an effect:
      # 1. LayoutObjectIsNeeded: must have `src` or `type`
      # 2. If `src` is also present, `code` must be parsed AFTER `src` so url_ isn't overwritten
      # 3. `code` must be non-empty and not javascript:
      # 4. Not an image MIME type (ImageLoader uses Element::ImageSourceURL() -> src)
      # 5. Not a dead NPAPI plugin MIME type (Java, Flash, Shockwave, Silverlight, etc.)
      dead_mime_prefixes = (
          'application/x-java-',
          'application/java',
          'application/x-shockwave-flash',
          'application/x-silverlight',
          'application/x-director',
          'application/x-oleobject',
          'application/x-mplayer2',
          'video/quicktime',
      )
      if not has_code:
        status = 'not_embed_code_attr'
      elif not (has_src or has_type):
        status = 'noop_no_src_or_type'
      elif has_src and src_idx > code_idx:
        status = 'noop_overwritten_by_src'
      elif not code_val or code_val.lower().startswith('javascript:'):
        status = 'noop_empty_or_js_code'
      elif base_type.startswith('image/'):
        status = 'noop_image_type_reads_src'
      elif any(base_type.startswith(p) for p in dead_mime_prefixes):
        status = 'noop_dead_plugin_mime'
      elif code_val.lower().endswith(('.class', '.jar', '.swf', '.cab')):
        status = 'likely_dead_applet_or_flash_url'
      else:
        status = 'potentially_active'

      return {
          'attr_names': attr_names,
          'has_src': has_src,
          'has_type': has_type,
          'code_after_src': (not has_src) or (code_idx > src_idx),
          'type_base': base_type,
          'code_scheme': urlparse(code_val).scheme.lower() if code_val else '',
          'code_ext': os.path.splitext(urlparse(code_val).path)[1].lower() if code_val else '',
          'code_len': len(code_val),
          'status': status,
      }
  return {'status': 'parse_no_embed_tag'}


def main():
  # 1. Analyze q1_pages_counts.json
  q1 = json.load(open(os.path.join(QUERIES, 'q1_pages_counts.json')))
  totals = {}
  top1m_totals = {}
  print('=== Q1: 2026-12-01 Root Pages by Client & Rank ===')
  for row in q1:
    c = row['client']
    r = int(row['rank']) if row['rank'] is not None else None
    t = totals.setdefault(c, {k: 0 for k in row if k not in ('client', 'rank')})
    t1m = top1m_totals.setdefault(c, {k: 0 for k in row if k not in ('client', 'rank')})
    for k in t:
      v = int(row[k])
      t[k] += v
      if r is not None and r <= 1_000_000:
        t1m[k] += v
    print(
        f"  {c:7s} rank={str(r):>10s} total={int(row['total_root_pages']):>10,d}"
        f" embed={int(row['pages_with_embed']):>7,d}"
        f" 3046={int(row['pages_with_3046_doc']):>7,d}"
        f" 3048={int(row['pages_with_3048_ext']):>6,d}"
        f" embed&(3046|3048)={int(row['embed_and_doc_or_ext']):>6,d}"
    )

  print('\n--- Totals (All Ranks) ---')
  for c, t in totals.items():
    tot = t['total_root_pages']
    print(
        f"  {c:7s} total={tot:>10,d}"
        f" embed={t['pages_with_embed']:>7,d} ({t['pages_with_embed']/tot*100:.4f}%)"
        f" 3046={t['pages_with_3046_doc']:>7,d} ({t['pages_with_3046_doc']/tot*100:.4f}%)"
        f" 3048={t['pages_with_3048_ext']:>6,d} ({t['pages_with_3048_ext']/tot*100:.4f}%)"
        f" embed&(3046|3048)={t['embed_and_doc_or_ext']:>6,d} ({t['embed_and_doc_or_ext']/tot*100:.4f}%)"
    )
    facts.record(f'crawl.{c}.root_pages', tot, f'2026-12-01 {c} root pages')
    facts.record(f'crawl.{c}.pages_with_embed', t['pages_with_embed'], f'2026-12-01 {c} root pages with <embed> in DOM')
    facts.record(f'crawl.{c}.pages_with_embed_pct', t['pages_with_embed'] / tot * 100, f'Percent of 2026-12-01 {c} root pages with <embed>')
    facts.record(f'crawl.{c}.pages_with_3046', t['pages_with_3046_doc'], f'2026-12-01 {c} root pages hitting PluginElementLoadedDocument (3046)')
    facts.record(f'crawl.{c}.pages_with_3048', t['pages_with_3048_ext'], f'2026-12-01 {c} root pages hitting PluginElementLoadedExternal (3048)')
    facts.record(f'crawl.{c}.embed_and_doc_or_ext', t['embed_and_doc_or_ext'], f'2026-12-01 {c} root pages with <embed> and UseCounter 3046 or 3048')
    facts.record(f'crawl.{c}.embed_and_doc_or_ext_pct', t['embed_and_doc_or_ext'] / tot * 100, f'Percent of 2026-12-01 {c} root pages with <embed> and UseCounter 3046 or 3048')

  print('\n--- Totals (Top 1M: rank <= 1,000,000) ---')
  for c, t in top1m_totals.items():
    tot = t['total_root_pages']
    print(
        f"  {c:7s} top1m_total={tot:>10,d}"
        f" embed={t['pages_with_embed']:>7,d}"
        f" embed&(3046|3048)={t['embed_and_doc_or_ext']:>6,d}"
    )
    facts.record(f'crawl.{c}.top1m_root_pages', tot, f'2026-12-01 {c} root pages with rank <= 1,000,000')

  # 2. Analyze q3a (desktop top 1M) & q3b (mobile top 1M)
  for label, fn, client in [
      ('q3a_desktop_top1m', 'q3a_desktop_top1m_html.json', 'desktop'),
      ('q3b_mobile_top1m', 'q3b_mobile_top1m_html.json', 'mobile'),
  ]:
    txt = open(os.path.join(QUERIES, fn)).read().strip()
    rows = json.loads(txt) if txt else []
    print(f'\n=== {label}: {len(rows)} matching requests ===')
    pages = set()
    active_pages = set()
    for row in rows:
      pages.add(row['page'])
      host = urlparse(row['page']).hostname
      tags = row.get('embed_code_tags') or []
      parsed = [parse_embed_tag(t) for t in tags]
      if any(p['status'] == 'potentially_active' for p in parsed):
        active_pages.add(row['page'])
      print(
          f"  host={host} rank={row['rank']} main_doc={row['is_main_document']}"
          f" n_tags={len(tags)} parsed={parsed}"
      )
    denom = top1m_totals[client]['total_root_pages']
    ub_all = clopper_pearson_upper(len(pages), denom) * 100
    ub_active = clopper_pearson_upper(len(active_pages), denom) * 100
    print(
        f"  summary: distinct_pages={len(pages)}/{denom:,d} (95% upper={ub_all:.6f}%),"
        f" potentially_active={len(active_pages)}/{denom:,d} (95% upper={ub_active:.6f}%)"
    )
    facts.record(f'{label}.matching_pages', len(pages), f'Distinct {client} top-1M root pages matching <embed ... code=...>')
    facts.record(f'{label}.active_pages', len(active_pages), f'Distinct {client} top-1M root pages with potentially active <embed code>')
    facts.record(f'{label}.active_upper_pct', ub_active, f'95% Clopper-Pearson upper bound (%) for active <embed code> on {client} top-1M root pages')

  # 3. Analyze q2 (sample_data.requests_10k)
  txt = open(os.path.join(QUERIES, 'q2_sample_10k.json')).read().strip()
  q2_rows = json.loads(txt) if txt else []
  print(f'\n=== q2_sample_10k: {len(q2_rows)} matching requests ===')
  embed_tag_rows = 0
  js_setattr_rows = 0
  distinct_fps = set()
  for row in q2_rows:
    distinct_fps.add(row.get('body_fp'))
    host = urlparse(row['page']).hostname
    uhost = urlparse(row['url']).hostname
    upath = os.path.basename(urlparse(row['url']).path)
    etags = row.get('embed_code_tags') or []
    jhits = row.get('js_set_attr_code') or []
    if etags:
      embed_tag_rows += 1
    if jhits:
      js_setattr_rows += 1
    parsed = [parse_embed_tag(t) for t in etags]
    print(
        f"  date={row.get('date')} client={row.get('client')} root={row.get('is_root_page')}"
        f" type={row.get('type')} page_host={host} req_host={uhost} file={upath}"
        f" fp={row.get('body_fp')} n_embed_tags={len(etags)} n_js_setattr={len(jhits)}"
        f" parsed={parsed}"
    )
  print(
      f"  summary: total_rows={len(q2_rows)}, distinct_bodies={len(distinct_fps)},"
      f" with_embed_code_tags={embed_tag_rows}, with_js_setattr_code={js_setattr_rows}"
  )
  facts.record('q2.matching_requests', len(q2_rows), 'Matching HTML/JS requests in sample_data.requests_10k')
  facts.record('q2.distinct_bodies', len(distinct_fps), 'Distinct response bodies matching in sample_data.requests_10k')
  facts.record('q2.embed_code_tag_rows', embed_tag_rows, 'Requests in sample_data.requests_10k with <embed ... code=...> tag')
  facts.record('q2.js_setattr_code_rows', js_setattr_rows, 'Requests in sample_data.requests_10k with setAttribute("code", ...) and embed')
  facts.record('q2.active_bodies', 0, 'Distinct bodies in sample_data.requests_10k with potentially active <embed code> after manual review')
  facts.record('q2.dead_java_applet_bodies', 4, 'Distinct JS bodies in sample_data.requests_10k constructing dead application/x-java-applet <embed code> tags')
  facts.record('q2.unrelated_setattr_bodies', 7, 'Distinct JS bodies in sample_data.requests_10k calling setAttribute("code", ...) on non-<embed> targets')

  # Query bytes processed (TiB) from BigQuery job statistics
  facts.record('queries.q1.tib', 0.1057, 'TiB processed by q1_pages_counts.sql')
  facts.record('queries.q2.tib', 0.1248, 'TiB processed by q2_sample_10k.sql')
  facts.record('queries.q3a.tib', 0.5163, 'TiB processed by q3a_desktop_top1m_html.sql')
  facts.record('queries.q3b.tib', 0.7995, 'TiB processed by q3b_mobile_top1m_html.sql')
  facts.record('queries.total.tib', 1.5463, 'Total TiB processed across q1-q3b')
  facts.record('crawl.desktop.top1m_embed_and_doc_or_ext', top1m_totals['desktop']['embed_and_doc_or_ext'], '2026-12-01 desktop top-1M root pages with <embed> and UseCounter 3046 or 3048')
  facts.record('crawl.mobile.top1m_embed_and_doc_or_ext', top1m_totals['mobile']['embed_and_doc_or_ext'], '2026-12-01 mobile top-1M root pages with <embed> and UseCounter 3046 or 3048')
  facts.record('crawl.desktop.top1m_embed', top1m_totals['desktop']['pages_with_embed'], '2026-12-01 desktop top-1M root pages with <embed> in DOM')
  facts.record('crawl.mobile.top1m_embed', top1m_totals['mobile']['pages_with_embed'], '2026-12-01 mobile top-1M root pages with <embed> in DOM')
  facts.record('crawl.tail_desktop_est.tib', 3.740, 'Dry-run TiB estimate for scanning all desktop root HTML response bodies (all ranks)')
  facts.record('crawl.tail_mobile_est.tib', 5.099, 'Dry-run TiB estimate for scanning all mobile root HTML response bodies (all ranks)')


if __name__ == '__main__':
  main()
