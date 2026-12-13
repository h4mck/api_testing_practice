package ru.practice;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import ru.practice.api.CharactersClient;
import ru.practice.api.RandomClient;
import ru.practice.api.UsersClient;
import ru.practice.audit.AuditSession;

@ExtendWith(AuditExtension.class)
public abstract class BaseApiCases {
    protected CharactersClient characters;
    protected UsersClient users;
    protected RandomClient random;
    private HttpClient client;
    @BeforeEach void openClient() {
        double seconds = Double.parseDouble(System.getenv().getOrDefault("API_TIMEOUT", "10"));
        if (!Double.isFinite(seconds) || seconds <= 0) { throw new IllegalArgumentException("API_TIMEOUT must be positive and finite"); }
        Duration timeout = Duration.ofMillis((long) (seconds * 1000));
        URI base = URI.create(System.getenv().getOrDefault("BASE_URL", "https://futuramaapi.com/"));
        if (!java.util.Set.of("http", "https").contains(base.getScheme()) || base.getHost() == null) { throw new IllegalArgumentException("Invalid BASE_URL"); }
        client = HttpClient.newBuilder().connectTimeout(timeout).build();
        var exchanges = AuditSession.current().requests();
        characters = new CharactersClient(client, base, timeout, exchanges);
        users = new UsersClient(client, base, timeout, exchanges); random = new RandomClient(client, base, timeout, exchanges);
    }
    @AfterEach void closeClient() { if (client != null) { client.close(); } }
    protected ObjectNode userData() {
        ObjectNode data = JsonSupport.object();
        data.put("email", "practice_" + UUID.randomUUID().toString().replace("-", "") + "@example.com");
        data.put("username", "practice_" + UUID.randomUUID().toString().replace("-", ""));
        data.put("password", "PracticeTest123!"); data.put("name", "Practice"); data.put("surname", "Automation");
        data.put("middleName", "Test"); data.put("isSubscribed", false); return data;
    }
}
