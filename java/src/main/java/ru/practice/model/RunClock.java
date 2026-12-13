package ru.practice.model;

import java.time.Instant;
import java.util.function.LongSupplier;

public final class RunClock {
    private final Instant origin;
    private final LongSupplier monotonic;
    private final long start;
    public RunClock() { this(Instant.now(), System::nanoTime); }
    public RunClock(Instant origin, LongSupplier monotonic) {
        this.origin = origin; this.monotonic = monotonic; this.start = monotonic.getAsLong();
    }
    public Instant now() { return origin.plusNanos(monotonic.getAsLong() - start); }
}
