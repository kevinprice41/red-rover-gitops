GRANT SELECT ON audit.* TO grafana;
GRANT SELECT ON telemetry.* TO grafana;
GRANT SELECT ON audit.* TO exporter;
GRANT SELECT ON telemetry.* TO exporter;

GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT ON audit.* TO audit_writer;
GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT ON telemetry.* TO telemetry_writer;
GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE ON product.* TO product_writer;

GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE ON loom.* TO loom_writer;
GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE ON loom_telemetry.* TO loom_writer;

GRANT CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE ON knowledge.* TO knowledge_writer;
GRANT SELECT ON loom.* TO knowledge_writer;
GRANT SELECT ON audit.* TO knowledge_writer;

GRANT SELECT ON loom.* TO knowledge_reader;
GRANT SELECT ON loom_telemetry.* TO knowledge_reader;
GRANT SELECT ON knowledge.* TO knowledge_reader;

GRANT BACKUP ON *.* TO backup;
GRANT CREATE DATABASE, DROP DATABASE, SELECT, INSERT ON audit_restore.* TO backup;
