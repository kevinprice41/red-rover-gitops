CREATE TABLE IF NOT EXISTS knowledge.assertions (
  assertion_id UUID,
  environment_id String,
  product_id String,
  generation UInt32,
  named_graph String,
  subject String,
  predicate String,
  object String,
  derivation String,
  evidence String,
  recorded_at DateTime
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, generation, named_graph, subject, predicate);

CREATE TABLE IF NOT EXISTS knowledge.observations (
  observation_id UUID,
  environment_id String,
  product_id String,
  kind String,
  subject String,
  predicate String,
  object String,
  evidence_ref String,
  observed_at DateTime
) ENGINE = MergeTree
ORDER BY (environment_id, kind, subject, observed_at)
TTL observed_at + INTERVAL 90 DAY;

CREATE TABLE IF NOT EXISTS knowledge.findings (
  finding_id UUID,
  environment_id String,
  product_id String,
  generation UInt32,
  code String,
  subject String,
  statement String,
  evidence String,
  status String,
  recorded_at DateTime
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, generation, code, subject);

CREATE TABLE IF NOT EXISTS knowledge.validations (
  environment_id String,
  product_id String,
  generation UInt32,
  conforms UInt8,
  report String,
  recorded_at DateTime
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, generation);
