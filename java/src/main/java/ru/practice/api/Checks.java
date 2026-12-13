package ru.practice.api;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.format.DateTimeFormatter;
import java.util.HashSet;
import java.util.Set;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import ru.practice.JsonSupport;

public final class Checks {
    private Checks() { }
    public static void require(boolean condition, String message) { if (!condition) { throw new AssertionError(message); } }
    public static JsonNode response(ApiResponse response, int status) {
        require(response.status() == status, response.method() + " " + response.path() + ": expected " + status + ", received " + response.status());
        require(response.contentType().split(";", 2)[0].equals("application/json"), "Expected JSON media type");
        require(!response.body().path("json_parse_error").asBoolean(), "Invalid JSON response"); return response.body();
    }
    public static void dateTime(JsonNode value) {
        require(value != null && value.isTextual(), "Expected ISO date-time string");
        try { DateTimeFormatter.ISO_DATE_TIME.parse(value.asText()); }
        catch (java.time.format.DateTimeParseException error) { throw new AssertionError("Invalid ISO date-time", error); }
    }
    public static JsonNode character(JsonNode data) {
        require(data.isObject(), "Expected character object");
        for (String field : List.of("id", "name", "gender", "status", "species", "createdAt")) { require(data.has(field), "Missing " + field); }
        require(data.path("id").isIntegralNumber() && data.path("name").isTextual(), "Invalid ID/name types");
        require(Set.of("MALE", "FEMALE", "UNKNOWN").contains(data.path("gender").asText()), "Invalid gender");
        require(Set.of("ALIVE", "DEAD", "UNKNOWN").contains(data.path("status").asText()), "Invalid status");
        require(Set.of("HUMAN", "ROBOT", "HEAD", "ALIEN", "MUTANT", "MONSTER", "UNKNOWN").contains(data.path("species").asText()), "Invalid species");
        dateTime(data.get("createdAt"));
        if (data.hasNonNull("image")) { require(data.path("image").isTextual() && data.path("image").asText().matches("https?://.*"), "Invalid image"); }
        return data;
    }
    public static JsonNode page(JsonNode data, int page, int size, boolean characters) {
        require(data.isObject() && data.path("items").isArray(), "Invalid page object");
        for (String field : List.of("total", "pages", "page", "size")) { require(data.path(field).isIntegralNumber(), "Invalid " + field); }
        require(data.path("total").asInt() >= 0 && data.path("pages").asInt() >= 0, "Negative page metadata");
        require(data.path("page").asInt() == page && data.path("size").asInt() == size, "Wrong page/size");
        int total = data.path("total").asInt();
        require(data.path("pages").asInt() == (int) Math.ceil((double) total / size), "Wrong pages count");
        require(data.path("items").size() == Math.min(size, Math.max(total - (page - 1) * size, 0)), "Wrong item count");
        Set<Long> ids = new HashSet<>();
        for (JsonNode item : data.path("items")) {
            require(item.path("id").isIntegralNumber() && ids.add(item.path("id").asLong()), "Duplicate/invalid ID");
            if (characters) { character(item); }
        }
        return data;
    }
    public static List<Long> ids(JsonNode page) {
        List<Long> ids = new ArrayList<>(); page.path("items").forEach(item -> ids.add(item.path("id").asLong())); return ids;
    }
    public static void sorted(List<Long> ids, boolean descending) {
        var sorted = ids.stream().sorted(descending ? Comparator.reverseOrder() : Comparator.naturalOrder()).toList();
        require(ids.equals(sorted), "IDs are not sorted");
    }
    public static void validation(ApiResponse response, String area, String field) {
        JsonNode data = response(response, 422);
        require(data.path("detail").isArray() && !data.path("detail").isEmpty(), "Missing validation detail");
        JsonNode expected = JsonSupport.MAPPER.valueToTree(List.of(area, field)); boolean found = false;
        for (var error : data.path("detail")) {
            if (expected.equals(error.path("loc"))) {
                found = true;
                require(error.path("msg").isTextual() && !error.path("msg").asText().isEmpty(), "Missing validation message");
                require(error.path("type").isTextual() && !error.path("type").asText().isEmpty(), "Missing validation type");
            }
        }
        require(found, "No validation error for " + expected);
    }
}
