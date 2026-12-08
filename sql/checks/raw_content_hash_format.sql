-- severity: error
-- description: RAW.RECORDS.content_hash is a 64-char sha256 hex digest
SELECT client_id, source_id, record_key, content_hash
FROM RAW.RECORDS
WHERE NOT REGEXP_LIKE(content_hash, '[0-9a-f]{64}')
