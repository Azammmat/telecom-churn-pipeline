\set ON_ERROR_STOP on
\getenv reader_password GRAFANA_DB_PASSWORD

SELECT 'CREATE ROLE grafana_reader LOGIN'
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles WHERE rolname = 'grafana_reader'
) \gexec

ALTER ROLE grafana_reader PASSWORD :'reader_password';

CREATE TABLE IF NOT EXISTS public.pipeline_results (
    cutoff DATE PRIMARY KEY,
    metrics JSONB NOT NULL,
    data_quality JSONB NOT NULL
);

GRANT USAGE ON SCHEMA public TO grafana_reader;
GRANT SELECT ON public.pipeline_results TO grafana_reader;
