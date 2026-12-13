package ru.practice.api;

import com.fasterxml.jackson.databind.node.ArrayNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

public final class CharactersClient extends ApiClient {
    public CharactersClient(HttpClient client, URI base, Duration timeout, ArrayNode exchanges) { super(client, base, timeout, exchanges); }
    public ApiResponse byId(Object id) throws Exception { return send("GET", "api/characters/" + id, Map.of(), null); }
    public ApiResponse list(Map<String, String> overrides) throws Exception {
        Map<String, String> query = new LinkedHashMap<>(Map.of("orderBy", "id", "orderByDirection", "asc", "page", "1", "size", "50"));
        query.putAll(overrides); return send("GET", "api/characters", query, null);
    }
}
