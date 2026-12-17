# Spark 3.5.3 oficial + conector S3A para leer el lago en MinIO (mismas versiones que la Actividad 3:
# Spark 3.5.3 trae Hadoop 3.3.4, así que hadoop-aws 3.3.4 y aws-java-sdk-bundle 1.12.262).
FROM apache/spark:3.5.3-scala2.12-java17-python3-ubuntu

USER root
ARG MAVEN=https://repo1.maven.org/maven2
RUN set -eux; cd /opt/spark/jars; \
    curl -fsSLO "$MAVEN/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar"; \
    curl -fsSLO "$MAVEN/com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar"; \
    ls -l hadoop-aws-*.jar aws-java-sdk-bundle-*.jar
USER spark
WORKDIR /opt/e3
