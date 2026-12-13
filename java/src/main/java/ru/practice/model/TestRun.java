package ru.practice.model;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.UUID;
import ru.practice.JsonSupport;

public final class TestRun {
    private final UUID id = UUID.randomUUID();
    private final ObjectNode data = JsonSupport.object();
    private final RunClock clock = new RunClock();
    public TestRun(String kind) {
        data.put("run_id", id.toString()); data.put("implementation", "java-oop");
        data.put("kind", kind); data.put("comparison_id", System.getenv("COMPARISON_ID"));
        data.put("framework", "JUnit Jupiter"); data.put("framework_version", "5.11.4");
        data.put("java_version", System.getProperty("java.version"));
        data.put("base_url", System.getenv().getOrDefault("BASE_URL", "https://futuramaapi.com/"));
        data.put("timeout_seconds", Double.parseDouble(System.getenv().getOrDefault("API_TIMEOUT", "10")));
        data.putNull("code_revision"); data.putNull("worktree_dirty");
        data.put("started_at", clock.now().toString()); data.putNull("finished_at");
        data.put("time_source", "UTC origin plus monotonic elapsed time");
        data.put("status", "RUNNING"); data.putNull("exit_code");
    }
    public UUID id() { return id; }
    public java.time.Instant now() { return clock.now(); }
    public ObjectNode json() { return data; }
    public void finish(boolean successful) {
        data.put("finished_at", clock.now().toString());
        data.put("status", successful ? "PASSED" : "FAILED"); data.put("exit_code", successful ? 0 : 1);
    }
}
