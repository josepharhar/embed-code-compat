SELECT
  page,
  rank,
  url,
  is_main_document,
  FARM_FINGERPRINT(response_body) AS body_fp,
  REGEXP_EXTRACT_ALL(response_body, r'(?i)<embed\b[^>]*[\s"\x27/]code\s*=[^>]*>') AS embed_code_tags,
  REGEXP_EXTRACT_ALL(response_body, r'(?is).{0,120}<embed\b[^>]*[\s"\x27/]code\s*=[^>]*>.{0,120}') AS contexts
FROM `httparchive.crawl.requests`
WHERE date = DATE('2026-12-01')
  AND client = 'desktop'
  AND is_root_page = TRUE
  AND type = 'html'
  AND rank <= 1000000
  AND REGEXP_CONTAINS(response_body, r'(?i)<embed\b[^>]*[\s"\x27/]code\s*=');
