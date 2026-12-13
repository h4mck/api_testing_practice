package ru.practice.model;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.Instant;
import java.util.UUID;
import java.util.function.Supplier;
import ru.practice.JsonSupport;

public final class TestResult {
    private final ObjectNode data = JsonSupport.object();
    private final ObjectNode phases = data.putObject("phases");
    private final ArrayNode requests = data.putArray("requests");
    private long phaseStart = System.nanoTime();
    private String phase = "setup";
    private String phaseError;
    private String forcedStatus;
    private final Supplier<Instant> clock;

    public TestResult(TestRun run, CaseDefinition definition, String variant, String nodeId) {
        this.clock = run::now;
        data.put("execution_id", UUID.randomUUID().toString()); data.put("run_id", run.id().toString());
        data.put("case_id", definition.id()); data.put("case_version", definition.version());
        data.put("variant_id", variant); data.put("attempt", 1); data.put("node_id", nodeId);
        ObjectNode parameters = data.putObject("parameters");
        definition.definition().path("variants").forEach(item -> {
            if (item.path("variant_id").asText().equals(variant)) { parameters.setAll((ObjectNode) item.path("parameters")); }
        });
        data.put("started_at", clock.get().toString()); data.putNull("finished_at");
        data.put("status", "RUNNING"); data.putNull("error_message"); data.put("duration_ms", 0.0);
    }
    public ArrayNode requests() { return requests; }
    public Instant now() { return clock.get(); }
    public ObjectNode json() { return data; }
    public void error(Throwable error, boolean infrastructure) {
        phaseError = error.getClass().getSimpleName();
        boolean aborted = phaseError.equals("TestAbortedException");
        String status = aborted ? "SKIPPED" : infrastructure || !(error instanceof AssertionError) ? "ERROR" : "FAILED";
        if (!"ERROR".equals(forcedStatus)) { forcedStatus = status; }
        data.put("error_message", phase + ": " + phaseError + ": " + error.getMessage());
    }
    public void next(String next) { closePhase(); phase = next; phaseStart = System.nanoTime(); phaseError = null; }
    private void closePhase() {
        ObjectNode entry = phases.putObject(phase);
        entry.put("duration_ms", (System.nanoTime() - phaseStart) / 1_000_000.0);
        entry.put("outcome", phaseError == null ? "passed" : "TestAbortedException".equals(phaseError) ? "skipped" : "failed");
        if (phaseError == null) { entry.putNull("error_type"); } else { entry.put("error_type", phaseError); }
    }
    public void finish(Throwable terminalError, boolean aborted) {
        if (terminalError != null && forcedStatus == null) { error(terminalError, !phase.equals("call")); }
        closePhase();
        data.put("status", forcedStatus != null ? forcedStatus : aborted ? "SKIPPED" : "PASSED");
        data.put("finished_at", clock.get().toString());
        double duration = 0;
        for (var value : phases) { duration += value.path("duration_ms").asDouble(); }
        data.put("duration_ms", duration);
    }
}
