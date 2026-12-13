package ru.practice.api;

import com.fasterxml.jackson.databind.JsonNode;

public record ApiResponse(int status, String contentType, JsonNode body, String method, String path) { }
