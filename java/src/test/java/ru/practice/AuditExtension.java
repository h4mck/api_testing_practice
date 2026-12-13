package ru.practice;

import org.junit.jupiter.api.extension.AfterTestExecutionCallback;
import org.junit.jupiter.api.extension.BeforeTestExecutionCallback;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.LifecycleMethodExecutionExceptionHandler;
import org.junit.jupiter.api.extension.TestExecutionExceptionHandler;
import ru.practice.audit.AuditSession;

public final class AuditExtension implements BeforeTestExecutionCallback, AfterTestExecutionCallback,
        TestExecutionExceptionHandler, LifecycleMethodExecutionExceptionHandler {
    @Override public void beforeTestExecution(ExtensionContext context) { AuditSession.current().next("call"); }
    @Override public void afterTestExecution(ExtensionContext context) { AuditSession.current().next("teardown"); }
    @Override public void handleTestExecutionException(ExtensionContext context, Throwable error) throws Throwable {
        AuditSession.current().error(error, false); throw error;
    }
    @Override public void handleBeforeEachMethodExecutionException(ExtensionContext context, Throwable error) throws Throwable {
        AuditSession.current().error(error, true); AuditSession.current().next("teardown"); throw error;
    }
    @Override public void handleAfterEachMethodExecutionException(ExtensionContext context, Throwable error) throws Throwable {
        AuditSession.current().error(error, true); throw error;
    }
}
