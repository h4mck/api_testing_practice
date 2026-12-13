package ru.practice;

import java.nio.file.Path;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import ru.practice.audit.AuditSession;
import ru.practice.audit.JsonResultsRepository;
import ru.practice.audit.PostgresResultsRepository;
import ru.practice.audit.ResultsRepository;

public final class Runner {
    private Runner() { }
    public static SummaryGeneratingListener execute(Class<?> cases, AuditSession session) {
        var request = LauncherDiscoveryRequestBuilder.request().selectors(DiscoverySelectors.selectClass(cases))
                .configurationParameter("junit.jupiter.execution.parallel.enabled", "false").build();
        var launcher = LauncherFactory.create(); var summary = new SummaryGeneratingListener(); var audit = new RunListener(session);
        launcher.registerTestExecutionListeners(audit, summary); launcher.execute(request);
        session.finish(!audit.containerFailure() && summary.getSummary().getTotalFailureCount() == 0 && summary.getSummary().getTestsFoundCount() > 0);
        return summary;
    }
    public static void main(String[] args) throws Exception {
        Path catalogue = Path.of(System.getenv().getOrDefault("CATALOGUE_PATH", "../docs/test_cases.json"));
        var session = new AuditSession(JsonSupport.MAPPER.readTree(catalogue.toFile()), "api");
        var summary = execute(FuturamaApiCases.class, session);
        summary.getSummary().printTo(new java.io.PrintWriter(System.out, true));
        summary.getSummary().printFailuresTo(new java.io.PrintWriter(System.out, true));
        if (session.results().size() != 16) { session.finish(false); }
        ResultsRepository database = System.getenv("JDBC_URL") == null ? null : new PostgresResultsRepository(
                System.getenv("JDBC_URL"), System.getenv("DB_USER"), System.getenv("DB_PASSWORD"));
        int exit = session.persist(new JsonResultsRepository(Path.of(System.getenv().getOrDefault("RESULTS_DIR", "target/api-results"))), database);
        System.out.println("Audit: " + session.document().path("summary")); System.exit(exit);
    }
}
