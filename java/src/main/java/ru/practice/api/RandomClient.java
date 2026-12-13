package ru.practice.api;

import com.fasterxml.jackson.databind.node.ArrayNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Map;

public final class RandomClient extends ApiClient {
    public RandomClient(HttpClient client, URI base, Duration timeout, ArrayNode exchanges) { super(client, base, timeout, exchanges); }
    public ApiResponse character() throws Exception { return send("GET", "api/random/character", Map.of(), null); }
}
