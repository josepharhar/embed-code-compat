SELECT
  client,
  rank,
  COUNT(*) AS total_root_pages,
  COUNTIF(SAFE.INT64(custom_metrics.element_count.embed) > 0) AS pages_with_embed,
  COUNTIF(EXISTS(SELECT 1 FROM UNNEST(features) WHERE id = '3046' AND type = 'default')) AS pages_with_3046_doc,
  COUNTIF(EXISTS(SELECT 1 FROM UNNEST(features) WHERE id = '3048' AND type = 'default')) AS pages_with_3048_ext,
  COUNTIF(
    SAFE.INT64(custom_metrics.element_count.embed) > 0
    AND EXISTS(SELECT 1 FROM UNNEST(features) WHERE id = '3046' AND type = 'default')
  ) AS embed_and_3046_doc,
  COUNTIF(
    SAFE.INT64(custom_metrics.element_count.embed) > 0
    AND EXISTS(SELECT 1 FROM UNNEST(features) WHERE id = '3048' AND type = 'default')
  ) AS embed_and_3048_ext,
  COUNTIF(
    SAFE.INT64(custom_metrics.element_count.embed) > 0
    AND EXISTS(SELECT 1 FROM UNNEST(features) WHERE id IN ('3046', '3048') AND type = 'default')
  ) AS embed_and_doc_or_ext
FROM `httparchive.crawl.pages`
WHERE date = DATE('2026-12-01')
  AND is_root_page = TRUE
GROUP BY client, rank
ORDER BY client, rank;
