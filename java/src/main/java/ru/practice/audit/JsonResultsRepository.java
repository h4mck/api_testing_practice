package ru.practice.audit;

import com.fasterxml.jackson.databind.JsonNode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import ru.practice.JsonSupport;

public final class JsonResultsRepository implements ResultsRepository {
    private final Path directory;
    public JsonResultsRepository(Path directory) { this.directory = directory; }
    @Override public boolean save(JsonNode document) throws Exception {
        Files.createDirectories(directory);
        Path target = directory.resolve(document.path("run").path("run_id").asText() + ".json");
        Path temporary = target.resolveSibling(target.getFileName() + ".tmp");
        Files.writeString(temporary, JsonSupport.MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(JsonSupport.redact(document)));
        Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        return true;
    }
}
