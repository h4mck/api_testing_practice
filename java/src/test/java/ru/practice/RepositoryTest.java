package ru.practice;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.sql.DriverManager;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import ru.practice.audit.PostgresResultsRepository;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

public final class RepositoryTest {
    private PostgresResultsRepository repository() {
        Assumptions.assumeTrue(System.getenv("JDBC_URL") != null, "Integration tests require Compose PostgreSQL");
        return new PostgresResultsRepository(System.getenv("JDBC_URL"), System.getenv("DB_USER"), System.getenv("DB_PASSWORD"));
    }
    @Test void idempotentImportAndConflictRejection() throws Exception {
        var repository = repository(); var document = AuditPipelineTest.successfulSession().document();
        assertTrue(repository.save(document)); assertFalse(repository.save(document));
        var changed = document.deepCopy(); ((ObjectNode) changed.path("run")).put("base_url", "https://different.invalid/");
        assertThrows(java.sql.SQLException.class, () -> repository.save(changed));
    }
    @Test void badResultRollsBackTheWholeRun() throws Exception {
        var repository = repository(); var document = AuditPipelineTest.successfulSession().document();
        ((ObjectNode) document.path("results").get(0)).put("duration_ms", -1);
        assertThrows(java.sql.SQLException.class, () -> repository.save(document));
        try (var connection = DriverManager.getConnection(System.getenv("JDBC_URL"), System.getenv("DB_USER"), System.getenv("DB_PASSWORD"));
             var statement = connection.prepareStatement("SELECT count(*) FROM audit.test_runs WHERE run_id = ?::uuid")) {
            statement.setString(1, document.path("run").path("run_id").asText());
            try (var rows = statement.executeQuery()) { rows.next(); assertEquals(0, rows.getInt(1)); }
        }
    }
    @Test void preventsCaseChangesWithoutVersionBump() throws Exception {
        var repository = repository(); var document = AuditPipelineTest.successfulSession().document();
        repository.save(document);
        var changed = AuditPipelineTest.successfulSession().document();
        ((ObjectNode) changed.path("test_cases").get(0)).put("title", "changed without version");
        assertThrows(java.sql.SQLException.class, () -> repository.save(changed));
    }
}
