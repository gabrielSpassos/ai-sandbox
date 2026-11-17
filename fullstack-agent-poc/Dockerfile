FROM eclipse-temurin:26-jdk

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        git \
        util-linux \
        python3 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin agent

WORKDIR /opt/feature-agent
COPY local_agent /opt/feature-agent/local_agent
ENV PYTHONPATH=/opt/feature-agent \
    JAVA_HOME=/opt/java/openjdk \
    AGENT_WORKSPACE=/workspace \
    AGENT_TASK_DIR=/task
USER 10001:10001
ENTRYPOINT ["python3", "-m", "local_agent.container"]
