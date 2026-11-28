FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ make libcurl4-openssl-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1000 workeruser \
    && useradd --system --uid 1000 --gid workeruser --shell /usr/sbin/nologin workeruser

WORKDIR /src
COPY Makefile ./
COPY src ./src
RUN make \
    && mkdir -p /var/log/worker \
    && chown -R workeruser:workeruser /src /var/log/worker

USER workeruser

CMD ["/src/robot"]
