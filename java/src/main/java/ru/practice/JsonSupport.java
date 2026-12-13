package ru.practice;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Set;

public final class JsonSupport {
    public static final ObjectMapper MAPPER = new ObjectMapper();
    private static final Set<String> SECRETS = Set.of("password", "access_token", "refresh_token", "authorization", "client_secret");
    private JsonSupport() { }
    public static ObjectNode object() { return MAPPER.createObjectNode(); }
    public static JsonNode redact(JsonNode value) {
        if (value.isObject()) {
            ObjectNode copy = object();
            value.fields().forEachRemaining(field -> {
                boolean passwordInput = field.getKey().equals("input") && value.path("loc").toString().contains("\"password\"");
                if (SECRETS.contains(field.getKey().toLowerCase(java.util.Locale.ROOT)) || passwordInput) {
                    copy.put(field.getKey(), "[REDACTED]");
                } else {
                    copy.set(field.getKey(), redact(field.getValue()));
                }
            });
            return copy;
        }
        if (value.isArray()) {
            var copy = MAPPER.createArrayNode();
            value.forEach(item -> copy.add(redact(item)));
            return copy;
        }
        return value.deepCopy();
    }
}
