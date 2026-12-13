package ru.practice;

import java.lang.reflect.Method;
import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.engine.support.descriptor.MethodSource;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import ru.practice.audit.AuditSession;

public final class RunListener implements TestExecutionListener {
    private final AuditSession session;
    private boolean containerFailure;
    public RunListener(AuditSession session) { this.session = session; }
    @Override public void executionStarted(TestIdentifier test) {
        if (!test.isTest()) { return; }
        MethodSource source = (MethodSource) test.getSource().orElseThrow();
        try {
            for (Method method : Class.forName(source.getClassName()).getDeclaredMethods()) {
                if (method.getName().equals(source.getMethodName()) && method.isAnnotationPresent(CaseId.class)) {
                    String caseId = method.getAnnotation(CaseId.class).value();
                    session.begin(test.getUniqueId(), caseId, caseId.equals("TC-001") ? test.getDisplayName() : "default"); return;
                }
            }
            throw new IllegalStateException("Test without CaseId: " + test.getDisplayName());
        } catch (ClassNotFoundException error) { throw new IllegalStateException(error); }
    }
    @Override public void executionFinished(TestIdentifier test, TestExecutionResult result) {
        if (test.isTest()) {
            session.end(test.getUniqueId(), result.getThrowable().orElse(null), result.getStatus() == TestExecutionResult.Status.ABORTED);
        } else if (result.getStatus() == TestExecutionResult.Status.FAILED) { containerFailure = true; }
    }
    public boolean containerFailure() { return containerFailure; }
}
