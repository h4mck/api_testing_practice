package ru.practice.audit;

import com.fasterxml.jackson.databind.JsonNode;
import java.sql.DriverManager;
import java.util.Properties;
import ru.practice.JsonSupport;

public final class PostgresResultsRepository implements ResultsRepository {
    private final String url;
    private final Properties properties = new Properties();
    public PostgresResultsRepository(String url, String user, String password) {
        this.url = url; properties.setProperty("user", user); properties.setProperty("password", password);
        properties.setProperty("connectTimeout", "3"); properties.setProperty("socketTimeout", "10");
    }
    @Override public boolean save(JsonNode document) throws Exception {
        try (var connection = DriverManager.getConnection(url, properties)) {
            connection.setAutoCommit(false);
            try (var statement = connection.prepareStatement("SELECT audit.import_document(?::jsonb)")) {
                statement.setString(1, JsonSupport.redact(document).toString());
                try (var rows = statement.executeQuery()) {
                    rows.next(); boolean inserted = rows.getBoolean(1); connection.commit(); return inserted;
                }
            } catch (Exception error) { connection.rollback(); throw error; }
        }
    }
}
