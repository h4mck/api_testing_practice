package ru.practice;

import java.util.stream.Stream;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInfo;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

@ExtendWith(AuditExtension.class)
public final class LifecycleProbeCases {
    static Stream<String> variants() { return Stream.of("fry", "bender"); }
    @BeforeEach void setup(TestInfo info) {
        if (info.getTestMethod().orElseThrow().getName().equals("setupFailure")) { throw new IllegalStateException("synthetic setup error"); }
    }
    @AfterEach void teardown(TestInfo info) {
        if (info.getTestMethod().orElseThrow().getName().equals("teardownFailure")) { throw new IllegalStateException("synthetic teardown error"); }
    }
    @CaseId("TC-001") @ParameterizedTest(name = "{0}") @MethodSource("variants") void passes(String variant) { }
    @CaseId("TC-002") @Test void assertionFailure() { throw new AssertionError("synthetic assertion"); }
    @CaseId("TC-003") @Test void setupFailure() { }
    @CaseId("TC-004") @Test void teardownFailure() { }
    @CaseId("TC-005") @Test void skip() { Assumptions.abort("synthetic skip"); }
    @CaseId("TC-006") @Test void runtimeFailure() { throw new IllegalStateException("synthetic runtime error"); }
}
