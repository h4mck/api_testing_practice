package ru.practice.audit;

import com.fasterxml.jackson.databind.JsonNode;

public interface ResultsRepository {
    boolean save(JsonNode document) throws Exception;
}
