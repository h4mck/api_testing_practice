package ru.practice.model;

import com.fasterxml.jackson.databind.JsonNode;

public record CaseDefinition(String id, String version, JsonNode definition) {
    public static CaseDefinition from(JsonNode definition) {
        return new CaseDefinition(definition.path("case_id").asText(), definition.path("case_version").asText(), definition);
    }
}
