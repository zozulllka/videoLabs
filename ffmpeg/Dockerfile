FROM alpine:3

RUN apk add --no-cache ffmpeg \
    && adduser -D -u 1000 worker \
    && mkdir /shared \
    && chown worker:worker /shared

COPY worker.sh /worker.sh
RUN chmod +x /worker.sh

USER worker

CMD ["/worker.sh"]
