-- Documented databases. Collector create_schema still owns otel tables.
-- Product tables stay with the product writer.
CREATE DATABASE IF NOT EXISTS telemetry;
CREATE DATABASE IF NOT EXISTS audit;
CREATE DATABASE IF NOT EXISTS product;
CREATE DATABASE IF NOT EXISTS loom;
CREATE DATABASE IF NOT EXISTS loom_telemetry;
CREATE DATABASE IF NOT EXISTS knowledge;
