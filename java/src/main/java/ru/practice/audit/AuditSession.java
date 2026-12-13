package ru.practice.audit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import ru.practice.JsonSupport;
import ru.practice.model.CaseDefinition;
import ru.practice.model.TestResult;
import ru.practice.model.TestRun;

public final class AuditSession {
    private static final ThreadLocal<TestResult> CURRENT = new ThreadLocal<>();
    private final JsonNode catalogue;
    private final TestRun run;
    private final Map<String, TestResult> results = new LinkedHashMap<>();
    public AuditSession(JsonNode catalogue, String kind) { this.catalogue = catalogue; this.run = new TestRun(kind); }
    public static TestResult current() { return CURRENT.get(); }
    public TestResult begin(String key, String caseId, String variant) {
        JsonNode definition = null;
        for (var item : catalogue.path("cases")) { if (item.path("case_id").asText().equals(caseId)) { definition = item; } }
        if (definition == null) { throw new IllegalArgumentException("Unknown case: " + caseId); }
        TestResult result = new TestResult(run, CaseDefinition.from(definition), variant, key);
        results.put(key, result); CURRENT.set(result); return result;
    }
    public void end(String key, Throwable error, boolean aborted) {
        results.get(key).finish(error, aborted); CURRENT.remove();
    }
    public void finish(boolean successful) { run.finish(successful); }
    public ObjectNode document() {
        ObjectNode document = JsonSupport.object(); document.put("schema_version", "1.1");
        document.set("catalogue_version", catalogue.path("catalogue_version")); document.set("test_cases", catalogue.path("cases"));
        document.set("run", run.json());
        var rows = document.putArray("results"); results.values().forEach(value -> rows.add(value.json()));
        ObjectNode summary = document.putObject("summary"); summary.put("total", results.size());
        summary.put("unique_cases", results.values().stream().map(r -> r.json().path("case_id").asText()).distinct().count());
        for (String status : List.of("PASSED", "FAILED", "ERROR", "SKIPPED", "RUNNING")) {
            summary.put(status.toLowerCase(java.util.Locale.ROOT), results.values().stream().filter(r -> r.json().path("status").asText().equals(status)).count());
        }
        return (ObjectNode) JsonSupport.redact(document);
    }
    public int persist(ResultsRepository file, ResultsRepository database) throws Exception {
        run.json().putObject("persistence").put("backend", database == null ? "json" : "postgresql").put("status", "SAVED");
        file.save(document());
        if (database != null) {
            try { database.save(document()); }
            catch (Exception error) {
                run.json().put("status", "ERROR"); run.json().put("exit_code", 3);
                run.json().putObject("persistence").put("backend", "postgresql").put("status", "ERROR").put("error_type", error.getClass().getSimpleName());
                file.save(document()); return 3;
            }
        }
        return run.json().path("exit_code").asInt();
    }
    public List<TestResult> results() { return new ArrayList<>(results.values()); }
}
