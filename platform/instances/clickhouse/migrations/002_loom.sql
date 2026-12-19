CREATE TABLE IF NOT EXISTS loom.records (
  key String,
  id String,
  generation UInt32,
  product_id String,
  namespace String,
  payload String,
  recorded_at DateTime
) ENGINE = MergeTree ORDER BY (generation, id);

CREATE TABLE IF NOT EXISTS loom.edges (
  key String,
  subject String,
  predicate String,
  object String,
  generation UInt32,
  product_id String,
  payload String,
  recorded_at DateTime
) ENGINE = MergeTree ORDER BY (generation, subject, predicate);

CREATE TABLE IF NOT EXISTS loom.chunks (
  key String,
  id String,
  generation UInt32,
  text String,
  recorded_at DateTime
) ENGINE = MergeTree ORDER BY (generation, id);

CREATE TABLE IF NOT EXISTS loom.code_index (
  id String,
  generation UInt32,
  revision String,
  payload String,
  recorded_at DateTime
) ENGINE = MergeTree ORDER BY (generation, id);
