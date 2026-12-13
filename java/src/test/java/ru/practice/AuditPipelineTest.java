package ru.practice;

import com.fasterxml.jackson.databind.JsonNode;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import ru.practice.audit.AuditSession;
import ru.practice.audit.JsonResultsRepository;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public final class AuditPipelineTest {
    @TempDir Path temporary;
    @Test void timestampsUseMonotonicElapsedTime() {
        var nanos = new java.util.concurrent.atomic.AtomicLong(100);
        var origin = java.time.Instant.parse("2026-10-19T00:00:00Z");
        var clock = new ru.practice.model.RunClock(origin, nanos::get);
        nanos.addAndGet(1_000_000_000L);
        assertEquals(origin.plusSeconds(1), clock.now());
    }
    static JsonNode catalogue() throws Exception {
        return JsonSupport.MAPPER.readTree(Path.of(System.getenv().getOrDefault("CATALOGUE_PATH", "../docs/test_cases.json")).toFile());
    }
    static AuditSession successfulSession() throws Exception {
        var session = new AuditSession(catalogue(), "diagnostic");
        var result = session.begin("probe", "TC-001", "fry"); result.next("call"); result.next("teardown");
        session.end("probe", null, false); session.finish(true); return session;
    }
    @Test void capturesLifecycleAndVariants() throws Exception {
        var session = new AuditSession(catalogue(), "diagnostic"); Runner.execute(LifecycleProbeCases.class, session);
        var summary = session.document().path("summary");
        assertEquals(7, summary.path("total").asInt()); assertEquals(6, summary.path("unique_cases").asInt());
        assertEquals(2, summary.path("passed").asInt()); assertEquals(1, summary.path("failed").asInt());
        assertEquals(3, summary.path("error").asInt()); assertEquals(1, summary.path("skipped").asInt());
        assertEquals(0, summary.path("running").asInt());
        assertEquals(7, session.results().stream().map(r -> r.json().path("execution_id").asText()).distinct().count());
    }
    @Test void persistsJsonAtomicallyAndRedacts() throws Exception {
        var session = successfulSession(); session.results().getFirst().requests().addObject().putObject("json").put("password", "secret-value");
        assertEquals(0, session.persist(new JsonResultsRepository(temporary), null));
        Path file = temporary.resolve(session.document().path("run").path("run_id").asText() + ".json");
        String content = java.nio.file.Files.readString(file);
        assertFalse(content.contains("secret-value")); assertTrue(content.contains("[REDACTED]"));
        assertEquals(JsonSupport.MAPPER.readTree(session.document().toString()), JsonSupport.MAPPER.readTree(file.toFile()));
    }
    @Test void databaseFailurePreservesRecoverableFile() throws Exception {
        var session = successfulSession();
        var unavailable = new ru.practice.audit.PostgresResultsRepository("jdbc:postgresql://127.0.0.1:1/missing", "missing", "missing");
        assertEquals(3, session.persist(new JsonResultsRepository(temporary), unavailable));
        JsonNode document = JsonSupport.MAPPER.readTree(temporary.resolve(session.document().path("run").path("run_id").asText() + ".json").toFile());
        assertEquals("ERROR", document.path("run").path("status").asText());
        assertEquals(1, document.path("summary").path("passed").asInt());
    }
    @Test void redactsNestedValidationAndTokens() throws Exception {
        var input = JsonSupport.MAPPER.readTree("{\"detail\":[{\"loc\":[\"body\",\"password\"],\"input\":\"secret\"}],\"access_token\":\"token\"}");
        assertFalse(JsonSupport.redact(input).toString().contains("secret"));
        assertEquals("[REDACTED]", JsonSupport.redact(input).path("access_token").asText());
    }
}
