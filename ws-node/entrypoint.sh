#!/bin/sh
P="${PORT:-8080}"
sed -e "s/__PORT__/$P/g" -e "s/__UUID__/$NODE_UUID/g" -e "s|__PATH__|$NODE_PATH|g" /etc/sing-box/config.json > /tmp/config.json
exec /usr/local/bin/sing-box run -c /tmp/config.json
