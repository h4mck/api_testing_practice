package ru.practice;

import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import ru.practice.api.Checks;

public final class FuturamaApiCases extends BaseApiCases {
    static Stream<Arguments> existingCharacters() { return Stream.of(Arguments.of("fry", 1, "Philip J. Fry"), Arguments.of("bender", 16, "Bender Bending Rodríguez")); }
    @CaseId("TC-001") @ParameterizedTest(name = "{0}") @MethodSource("existingCharacters")
    void existingCharacter(String variant, int id, String name) throws Exception {
        var data = Checks.character(Checks.response(characters.byId(id), 200));
        Checks.require(data.path("id").asInt() == id && data.path("name").asText().equals(name), "Wrong character ID/name");
    }
    @CaseId("TC-002") @Test void missingCharacter() throws Exception {
        Checks.require(Checks.response(characters.byId(0), 404).path("detail").asText().equals("Character not found"), "Wrong missing-character detail");
    }
    @CaseId("TC-003") @Test void defaultPage() throws Exception {
        Checks.sorted(Checks.ids(Checks.page(Checks.response(characters.list(Map.of()), 200), 1, 50, true)), false);
    }
    @CaseId("TC-004") @Test void randomCharacter() throws Exception { Checks.character(Checks.response(random.character(), 200)); }
    @CaseId("TC-005") @Test void createAndFindUser() throws Exception {
        var body = userData(); var created = Checks.response(users.create(body), 201);
        Checks.require(created.path("id").isIntegralNumber(), "User ID must be integer");
        for (String field : List.of("email", "username", "name", "surname", "middleName", "isSubscribed")) {
            Checks.require(body.path(field).equals(created.path(field)), "Wrong created-user field: " + field);
        }
        Checks.require(created.path("isConfirmed").isBoolean(), "isConfirmed must be boolean"); Checks.dateTime(created.get("createdAt"));
        var page = Checks.page(Checks.response(users.search(body.path("username").asText()), 200), 1, 50, false);
        var found = Stream.of(page.path("items")).flatMap(items -> java.util.stream.StreamSupport.stream(items.spliterator(), false))
                .filter(user -> user.path("username").equals(body.path("username"))).toList();
        Checks.require(found.size() == 1, "Expected one exact username match");
        for (String field : List.of("id", "username", "name", "surname", "isConfirmed")) { Checks.require(created.path(field).equals(found.getFirst().path(field)), "Search mismatch: " + field); }
    }
    @CaseId("TC-006") @Test void nonIntegerId() throws Exception { Checks.validation(characters.byId("abc"), "path", "character_id"); }
    @CaseId("TC-007") @Test void minimumPageSize() throws Exception {
        var page = Checks.page(Checks.response(characters.list(Map.of("size", "1")), 200), 1, 1, true);
        Checks.require(page.path("total").asInt() >= 1, "At least one character required");
    }
    @CaseId("TC-008") @Test void secondPage() throws Exception {
        var first = Checks.page(Checks.response(characters.list(Map.of("page", "1", "size", "5")), 200), 1, 5, true);
        var second = Checks.page(Checks.response(characters.list(Map.of("page", "2", "size", "5")), 200), 2, 5, true);
        Checks.require(first.path("total").asInt() >= 10 && first.path("total").equals(second.path("total")), "Stable dataset with >=10 characters required");
        var a = Checks.ids(first); var b = Checks.ids(second); Checks.sorted(a, false); Checks.sorted(b, false);
        Checks.require(a.stream().noneMatch(b::contains) && a.getLast() < b.getFirst(), "Overlapping or unordered pages");
    }
    @CaseId("TC-009") @Test void descendingOrder() throws Exception {
        var page = Checks.page(Checks.response(characters.list(Map.of("orderByDirection", "desc", "size", "10")), 200), 1, 10, true);
        Checks.require(page.path("items").size() >= 2, "At least two characters required"); Checks.sorted(Checks.ids(page), true);
    }
    @CaseId("TC-010") @Test void genderFilter() throws Exception { filter("gender", "female", "FEMALE"); }
    @CaseId("TC-011") @Test void speciesFilter() throws Exception { filter("species", "robot", "ROBOT"); }
    private void filter(String field, String query, String expected) throws Exception {
        var page = Checks.page(Checks.response(characters.list(Map.of(field, query, "size", "10")), 200), 1, 10, true);
        Checks.require(!page.path("items").isEmpty(), "Expected nonempty filtered dataset");
        for (var item : page.path("items")) { Checks.require(item.path(field).asText().equals(expected), "Filter ignored"); }
    }
    @CaseId("TC-012") @Test void invalidPage() throws Exception { Checks.validation(characters.list(Map.of("page", "0")), "query", "page"); }
    @CaseId("TC-013") @Test void invalidSize() throws Exception { Checks.validation(characters.list(Map.of("size", "101")), "query", "size"); }
    @CaseId("TC-014") @Test void invalidEmail() throws Exception { var data = userData(); data.put("email", "not-an-email"); Checks.validation(users.create(data), "body", "email"); }
    @CaseId("TC-015") @Test void shortPassword() throws Exception { var data = userData(); data.put("password", "short12"); Checks.validation(users.create(data), "body", "password"); }
}
