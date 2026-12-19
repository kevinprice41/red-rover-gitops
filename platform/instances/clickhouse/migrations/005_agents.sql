CREATE DATABASE IF NOT EXISTS agents;

CREATE TABLE IF NOT EXISTS agents.sessions (
  session_id String,
  environment_id String,
  product_id String,
  caller_sub String,
  status String,
  created_at String
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, session_id);

CREATE TABLE IF NOT EXISTS agents.runs (
  run_id String,
  session_id String,
  environment_id String,
  product_id String,
  caller_sub String,
  goal String,
  generation UInt32,
  workflow String,
  input String,
  status String,
  created_at String,
  updated_at String,
  plan_id String,
  output String,
  error String
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, session_id, run_id);

CREATE TABLE IF NOT EXISTS agents.turns (
  turn_id String,
  session_id String,
  run_id String,
  text String,
  created_at String
) ENGINE = MergeTree
ORDER BY (session_id, created_at)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 90 DAY;

CREATE TABLE IF NOT EXISTS agents.plans (
  session_id String,
  plan_id String,
  revision UInt32,
  body String,
  created_at String
) ENGINE = MergeTree
ORDER BY (session_id, plan_id, revision);

CREATE TABLE IF NOT EXISTS agents.checkpoints (
  run_id String,
  session_id String,
  step_id String,
  attempt_id String,
  status String,
  result String,
  created_at String
) ENGINE = MergeTree
ORDER BY (run_id, step_id)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 90 DAY;

CREATE TABLE IF NOT EXISTS agents.facts (
  factId String,
  sessionId String,
  session_id String,
  productId String,
  product_id String,
  generation UInt32,
  statement String,
  citations String,
  source String,
  runId String,
  run_id String,
  created_at String
) ENGINE = MergeTree
ORDER BY (session_id, created_at)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 90 DAY;

CREATE TABLE IF NOT EXISTS agents.registry (
  capability_id String,
  version String,
  digest String,
  product_scope String,
  published_at DateTime
) ENGINE = MergeTree
ORDER BY (capability_id, version);
