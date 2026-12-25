-- Collector create_schema reads lookup tables such as otel_traces_trace_id_ts.
GRANT SELECT ON audit.* TO audit_writer;
GRANT SELECT ON telemetry.* TO telemetry_writer;
