package ru.practice.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import ru.practice.audit.AuditSession;
import java.util.Map;
import java.util.stream.Collectors;
import ru.practice.JsonSupport;

public abstract class ApiClient {
    private final HttpClient client;
    private final URI base;
    private final Duration timeout;
    private final ArrayNode exchanges;
    protected ApiClient(HttpClient client, URI base, Duration timeout, ArrayNode exchanges) {
        this.client = client; this.base = base; this.timeout = timeout; this.exchanges = exchanges;
    }
    protected ApiResponse send(String method, String path, Map<String, String> query, JsonNode body) throws Exception {
        String encoded = query.entrySet().stream().map(entry -> encode(entry.getKey()) + "=" + encode(entry.getValue())).collect(Collectors.joining("&"));
        URI uri = base.resolve(path + (encoded.isEmpty() ? "" : "?" + encoded));
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri).timeout(timeout);
        if (body == null) { builder.GET(); }
        else { builder.header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body.toString())); }
        ObjectNode event = exchanges.addObject(); event.put("method", method); event.put("path", uri.getPath());
        event.set("query", JsonSupport.MAPPER.valueToTree(query));
        if (body == null) { event.putNull("json"); } else { event.set("json", JsonSupport.redact(body)); }
        event.put("started_at", AuditSession.current().now().toString()); event.putNull("status_code");
        event.putNull("duration_ms"); event.putNull("response_json");
        long started = System.nanoTime();
        var response = client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
        event.put("duration_ms", (System.nanoTime() - started) / 1_000_000.0); event.put("status_code", response.statusCode());
        JsonNode data;
        try { data = JsonSupport.MAPPER.readTree(response.body()); }
        catch (com.fasterxml.jackson.core.JsonProcessingException error) { data = JsonSupport.object().put("json_parse_error", true); }
        event.set("response_json", JsonSupport.redact(data));
        return new ApiResponse(response.statusCode(), response.headers().firstValue("Content-Type").orElse(""), data, method, path);
    }
    private static String encode(String value) { return URLEncoder.encode(value, StandardCharsets.UTF_8); }
}
