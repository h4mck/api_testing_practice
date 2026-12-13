-- Summary of API runs, excluding synthetic diagnostics.
SELECT * FROM audit.run_summary WHERE kind = 'api' ORDER BY started_at;

-- History of the two variants of TC-001.
SELECT implementation, case_id, variant_id, status, duration_ms, started_at
FROM audit.case_history WHERE kind = 'api' AND case_id = 'TC-001'
ORDER BY started_at, variant_id;

-- Same comparison group, requirement and parameter variant in both languages.
SELECT p.comparison_id, p.case_id, p.variant_id,
       p.status AS python_status, j.status AS java_status,
       p.duration_ms AS python_ms, j.duration_ms AS java_ms
FROM audit.case_history p JOIN audit.case_history j
 ON p.comparison_id = j.comparison_id AND p.case_id = j.case_id
 AND p.case_version = j.case_version AND p.variant_id = j.variant_id AND p.attempt = j.attempt
WHERE p.kind = 'api' AND j.kind = 'api'
 AND p.implementation = 'python-procedural' AND j.implementation = 'java-oop'
ORDER BY p.comparison_id, p.case_id, p.variant_id;
