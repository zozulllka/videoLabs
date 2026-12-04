FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /data

COPY worker.sh /worker.sh
RUN chmod +x /worker.sh

CMD ["/worker.sh"]
