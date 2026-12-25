CREATE TABLE IF NOT EXISTS agents.run_events (
  run_id String,
  seq UInt32,
  event_id String,
  event_type String,
  body String,
  created_at String
) ENGINE = MergeTree
ORDER BY (run_id, seq)
TTL parseDateTimeBestEffort(created_at) + INTERVAL 90 DAY;
