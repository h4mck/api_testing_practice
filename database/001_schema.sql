CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS audit.schema_migrations (
    version integer PRIMARY KEY,
    installed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit.test_cases (
    case_id text NOT NULL CHECK (case_id ~ '^TC-[0-9]{3}$'),
    case_version text NOT NULL CHECK (case_version <> ''),
    title text NOT NULL CHECK (title <> ''),
    requirement_id text NOT NULL,
    component text NOT NULL,
    test_type text NOT NULL CHECK (test_type IN ('positive', 'negative')),
    priority text NOT NULL CHECK (priority IN ('high', 'medium', 'low')),
    definition jsonb NOT NULL CHECK (jsonb_typeof(definition) = 'object'),
    PRIMARY KEY (case_id, case_version)
);

CREATE TABLE IF NOT EXISTS audit.test_runs (
    run_id uuid PRIMARY KEY,
    comparison_id text,
    kind text NOT NULL DEFAULT 'api' CHECK (kind IN ('api', 'diagnostic')),
    implementation text NOT NULL CHECK (implementation IN ('python-procedural', 'java-oop')),
    framework text NOT NULL,
    framework_version text NOT NULL,
    runtime_version text NOT NULL,
    base_url text NOT NULL,
    timeout_seconds numeric NOT NULL CHECK (timeout_seconds > 0 AND timeout_seconds < 86400),
    catalogue_version text NOT NULL,
    schema_version text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('PASSED', 'FAILED', 'ERROR')),
    exit_code integer NOT NULL CHECK (exit_code >= 0),
    metadata jsonb NOT NULL CHECK (jsonb_typeof(metadata) = 'object'),
    document_sha256 text NOT NULL CHECK (length(document_sha256) = 64),
    CHECK (finished_at >= started_at),
    CHECK ((status = 'PASSED' AND exit_code = 0) OR (status <> 'PASSED' AND exit_code <> 0))
);

CREATE TABLE IF NOT EXISTS audit.test_results (
    execution_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES audit.test_runs(run_id),
    case_id text NOT NULL,
    case_version text NOT NULL,
    variant_id text NOT NULL CHECK (variant_id <> ''),
    attempt integer NOT NULL CHECK (attempt >= 1),
    node_id text NOT NULL,
    parameters jsonb NOT NULL CHECK (jsonb_typeof(parameters) = 'object'),
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    duration_ms numeric(16,3) NOT NULL CHECK (duration_ms >= 0 AND duration_ms < 1000000000000),
    status text NOT NULL CHECK (status IN ('PASSED', 'FAILED', 'ERROR', 'SKIPPED')),
    error_message text,
    phases jsonb NOT NULL CHECK (jsonb_typeof(phases) = 'object'),
    requests jsonb NOT NULL CHECK (jsonb_typeof(requests) = 'array'),
    FOREIGN KEY (case_id, case_version) REFERENCES audit.test_cases(case_id, case_version),
    UNIQUE (run_id, case_id, case_version, variant_id, attempt),
    CHECK (finished_at >= started_at)
);

CREATE INDEX IF NOT EXISTS ix_runs_comparison ON audit.test_runs(comparison_id, implementation) WHERE comparison_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_runs_started ON audit.test_runs(started_at DESC);
CREATE INDEX IF NOT EXISTS ix_results_history ON audit.test_results(case_id, variant_id, started_at DESC);
CREATE INDEX IF NOT EXISTS ix_results_run_status ON audit.test_results(run_id, status);

CREATE OR REPLACE FUNCTION audit.import_document(document jsonb) RETURNS boolean
LANGUAGE plpgsql AS $$
DECLARE
    run_data jsonb := document->'run';
    item jsonb;
    run_uuid uuid := (run_data->>'run_id')::uuid;
    digest text := encode(sha256(convert_to(document::text, 'UTF8')), 'hex');
    existing_digest text;
    actual_summary jsonb;
BEGIN
    IF document->>'schema_version' NOT IN ('1.0', '1.1')
       OR jsonb_typeof(document->'test_cases') IS DISTINCT FROM 'array'
       OR jsonb_typeof(document->'results') IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'Unsupported or malformed audit document' USING ERRCODE = '23514';
    END IF;
    INSERT INTO audit.test_runs VALUES (
        run_uuid, run_data->>'comparison_id', coalesce(run_data->>'kind', 'api'),
        run_data->>'implementation', run_data->>'framework', run_data->>'framework_version',
        coalesce(run_data->>'python_version', run_data->>'java_version'),
        run_data->>'base_url', (run_data->>'timeout_seconds')::numeric,
        document->>'catalogue_version', document->>'schema_version',
        (run_data->>'started_at')::timestamptz, (run_data->>'finished_at')::timestamptz,
        run_data->>'status', (run_data->>'exit_code')::integer, run_data, digest
    ) ON CONFLICT (run_id) DO NOTHING;
    IF NOT FOUND THEN
        SELECT document_sha256 INTO existing_digest FROM audit.test_runs WHERE run_id = run_uuid;
        IF existing_digest <> digest THEN
            RAISE EXCEPTION 'Run ID already belongs to a different document' USING ERRCODE = '23514';
        END IF;
        RETURN false;
    END IF;
    IF EXISTS (SELECT 1 FROM jsonb_array_elements(document->'test_cases') c
               GROUP BY c->>'case_id', c->>'case_version' HAVING count(*) > 1) THEN
        RAISE EXCEPTION 'Duplicate catalogue definitions' USING ERRCODE = '23514';
    END IF;
    FOR item IN SELECT * FROM jsonb_array_elements(document->'test_cases') LOOP
        INSERT INTO audit.test_cases VALUES (
            item->>'case_id', item->>'case_version', item->>'title', item->>'requirement_id',
            item->>'component', item->>'test_type', item->>'priority', item
        ) ON CONFLICT DO NOTHING;
        IF (SELECT definition FROM audit.test_cases
            WHERE case_id = item->>'case_id' AND case_version = item->>'case_version') <> item THEN
            RAISE EXCEPTION 'Case definition changed without a new version: %', item->>'case_id' USING ERRCODE = '23514';
        END IF;
    END LOOP;
    FOR item IN SELECT * FROM jsonb_array_elements(document->'results') LOOP
        IF (item->>'run_id')::uuid IS DISTINCT FROM run_uuid THEN
            RAISE EXCEPTION 'Result references a different run' USING ERRCODE = '23514';
        END IF;
        INSERT INTO audit.test_results VALUES (
            (item->>'execution_id')::uuid, run_uuid, item->>'case_id', item->>'case_version',
            item->>'variant_id', (item->>'attempt')::integer, item->>'node_id', item->'parameters',
            (item->>'started_at')::timestamptz, (item->>'finished_at')::timestamptz,
            (item->>'duration_ms')::numeric, item->>'status', item->>'error_message',
            item->'phases', item->'requests'
        );
    END LOOP;
    SELECT jsonb_build_object(
        'total', count(*), 'unique_cases', count(DISTINCT case_id),
        'passed', count(*) FILTER (WHERE status = 'PASSED'),
        'failed', count(*) FILTER (WHERE status = 'FAILED'),
        'error', count(*) FILTER (WHERE status = 'ERROR'),
        'skipped', count(*) FILTER (WHERE status = 'SKIPPED'), 'running', 0
    ) INTO actual_summary FROM audit.test_results WHERE run_id = run_uuid;
    IF actual_summary IS DISTINCT FROM document->'summary' THEN
        RAISE EXCEPTION 'Summary does not match results' USING ERRCODE = '23514';
    END IF;
    IF run_data->>'status' = 'PASSED' AND (
        (actual_summary->>'total')::integer = 0 OR
        (actual_summary->>'failed')::integer + (actual_summary->>'error')::integer > 0
    ) THEN
        RAISE EXCEPTION 'A passed run must contain tests and no failures/errors' USING ERRCODE = '23514';
    END IF;
    RETURN true;
END;
$$;

CREATE OR REPLACE VIEW audit.run_summary AS
SELECT r.run_id, r.comparison_id, r.kind, r.implementation, r.status, r.started_at, r.finished_at,
       count(t.execution_id) AS total, count(DISTINCT t.case_id) AS unique_cases,
       count(*) FILTER (WHERE t.status = 'PASSED') AS passed,
       count(*) FILTER (WHERE t.status = 'FAILED') AS failed,
       count(*) FILTER (WHERE t.status = 'ERROR') AS errors,
       count(*) FILTER (WHERE t.status = 'SKIPPED') AS skipped,
       coalesce(sum(t.duration_ms), 0) AS test_duration_ms
FROM audit.test_runs r LEFT JOIN audit.test_results t USING (run_id)
GROUP BY r.run_id;

CREATE OR REPLACE VIEW audit.case_history AS
SELECT r.implementation, r.comparison_id, r.kind, t.*
FROM audit.test_results t JOIN audit.test_runs r USING (run_id);

INSERT INTO audit.schema_migrations(version) VALUES (1) ON CONFLICT DO NOTHING;
