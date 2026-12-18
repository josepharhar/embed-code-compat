SELECT
  date,
  client,
  is_root_page,
  rank,
  page,
  url,
  type,
  is_main_document,
  FARM_FINGERPRINT(response_body) AS body_fp,
  REGEXP_EXTRACT_ALL(response_body, r'(?i)<embed\b[^>]*[\s"\x27/]code\s*=[^>]*>') AS embed_code_tags,
  REGEXP_EXTRACT_ALL(response_body, r'(?is).{0,100}setAttribute\s*\(\s*["\x27]code["\x27][^)]{0,100}\)') AS js_set_attr_code
FROM `httparchive.sample_data.requests_10k`
WHERE type IN ('html', 'script')
  AND (
    REGEXP_CONTAINS(response_body, r'(?i)<embed\b[^>]*[\s"\x27/]code\s*=')
    OR (
      REGEXP_CONTAINS(response_body, r'(?i)setAttribute\s*\(\s*["\x27]code["\x27]')
      AND REGEXP_CONTAINS(response_body, r'(?i)\bembed\b')
    )
  );
