CREATE DATABASE IF NOT EXISTS evals;

CREATE TABLE IF NOT EXISTS evals.definitions (
  evaluation_id String,
  version String,
  digest String,
  scope String,
  body String,
  published_at String
) ENGINE = MergeTree
ORDER BY (evaluation_id, version);

CREATE TABLE IF NOT EXISTS evals.cases_def (
  case_id String,
  version String,
  digest String,
  scope String,
  body String,
  published_at String
) ENGINE = MergeTree
ORDER BY (case_id, version);

CREATE TABLE IF NOT EXISTS evals.fixtures (
  fixture_id String,
  version String,
  digest String,
  body String,
  published_at String
) ENGINE = MergeTree
ORDER BY (fixture_id, version);

CREATE TABLE IF NOT EXISTS evals.executions (
  eval_run_id String,
  environment_id String,
  product_id String,
  caller_sub String,
  evaluation_id String,
  version String,
  status String,
  body String,
  created_at String
) ENGINE = MergeTree
ORDER BY (environment_id, product_id, eval_run_id)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 365 DAY;

CREATE TABLE IF NOT EXISTS evals.case_results (
  eval_run_id String,
  case_id String,
  run_id String,
  body String,
  created_at String
) ENGINE = MergeTree
ORDER BY (eval_run_id, case_id)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 365 DAY;
