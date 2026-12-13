package ru.practice.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Map;

public final class UsersClient extends ApiClient {
    public UsersClient(HttpClient client, URI base, Duration timeout, ArrayNode exchanges) { super(client, base, timeout, exchanges); }
    public ApiResponse create(JsonNode data) throws Exception { return send("POST", "api/users", Map.of(), data); }
    public ApiResponse search(String username) throws Exception { return send("GET", "api/users", Map.of("query", username, "page", "1", "size", "50"), null); }
}
