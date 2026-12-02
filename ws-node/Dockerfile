FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/* && \
    curl -fsSL https://github.com/SagerNet/sing-box/releases/download/v1.14.7/sing-box-1.14.7-linux-amd64.tar.gz -o /tmp/sb.tar.gz && \
    tar -xzf /tmp/sb.tar.gz -C /tmp && \
    cp /tmp/sing-box-1.14.7-linux-amd64/sing-box /usr/local/bin/sing-box && \
    (cp /tmp/sing-box-1.14.7-linux-amd64/libcronet.so /usr/local/bin/ || true) && \
    rm -rf /tmp/sb.tar.gz /tmp/sing-box-1.14.7-linux-amd64 && \
    /usr/local/bin/sing-box version
COPY config.json /etc/sing-box/config.json
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
