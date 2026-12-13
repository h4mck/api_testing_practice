FROM maven:3.9.9-eclipse-temurin-21
WORKDIR /app/java
COPY java/pom.xml pom.xml
COPY java/settings.xml /root/.m2/settings.xml
RUN mvn -B -ntp dependency:go-offline
COPY java/src src
COPY docs/test_cases.json /app/docs/test_cases.json
RUN mvn -B -ntp test-compile dependency:copy-dependencies -DincludeScope=test
CMD ["java", "-javaagent:/root/.m2/repository/org/jacoco/org.jacoco.agent/0.8.12/org.jacoco.agent-0.8.12-runtime.jar=destfile=/artifacts/java/coverage.exec,append=false", "-cp", "target/classes:target/test-classes:target/dependency/*", "ru.practice.Runner"]
