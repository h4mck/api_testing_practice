package ru.practice;

import java.util.List;
import org.junit.jupiter.api.Test;
import ru.practice.api.ApiResponse;
import ru.practice.api.Checks;
import static org.junit.jupiter.api.Assertions.assertThrows;

public final class ChecksTest {
    @Test void rejectsWrongStatusMediaTypeAndSorting() {
        assertThrows(AssertionError.class, () -> Checks.response(new ApiResponse(500, "application/json", JsonSupport.object(), "GET", "/"), 200));
        assertThrows(AssertionError.class, () -> Checks.response(new ApiResponse(200, "text/html", JsonSupport.object(), "GET", "/"), 200));
        assertThrows(AssertionError.class, () -> Checks.sorted(List.of(1L, 2L), true));
    }
    @Test void rejectsInvalidCharacterPageAndDate() throws Exception {
        assertThrows(AssertionError.class, () -> Checks.character(JsonSupport.object()));
        assertThrows(AssertionError.class, () -> Checks.page(JsonSupport.object(), 1, 50, true));
        assertThrows(AssertionError.class, () -> Checks.dateTime(JsonSupport.MAPPER.valueToTree("yesterday")));
    }
    @Test void rejectsMissingValidationLocation() throws Exception {
        var body = JsonSupport.MAPPER.readTree("{\"detail\":[{\"loc\":[\"body\",\"email\"],\"msg\":\"invalid\",\"type\":\"value_error\"}]}");
        var response = new ApiResponse(422, "application/json", body, "POST", "/api/users");
        Checks.validation(response, "body", "email");
        assertThrows(AssertionError.class, () -> Checks.validation(response, "body", "password"));
    }
}
