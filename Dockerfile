# geth 1.13.x is the last line that can seal Clique blocks. The official image is
# no longer updated, so rebuild that exact release with a current Go toolchain
# and patched modules.
FROM golang:1.26-alpine AS build
ENV GOTOOLCHAIN=auto
RUN apk add --no-cache git gcc musl-dev linux-headers
RUN git clone --quiet --depth 1 --branch v1.13.15 https://github.com/ethereum/go-ethereum /src
WORKDIR /src
RUN test "$(git rev-parse HEAD)" = c5ba367eb6232e3eddd7d6226bfd374449c63164
RUN go get golang.org/x/crypto@v0.60.0 golang.org/x/net@v0.63.0 golang.org/x/sys@v0.50.0 \
        google.golang.org/protobuf@v1.36.12 github.com/golang/protobuf@v1.5.4 \
        github.com/golang-jwt/jwt/v4@v4.5.2 github.com/supranational/blst@v0.3.15 \
        github.com/gorilla/websocket@v1.5.3 \
    && go mod tidy
# checklinkname=0: an old dependency (fjl/memsize) predates Go 1.23's check.
RUN COMMIT=$(git rev-parse HEAD) && go build -trimpath \
        -ldflags="-s -w -checklinkname=0 -X github.com/ethereum/go-ethereum/internal/version.gitCommit=$COMMIT" \
        -o /geth ./cmd/geth

FROM alpine:3.22
# Match the host user so the bind-mounted keystore and secrets stay readable.
ARG CHAIN_UID=1000
RUN apk upgrade --no-cache \
    && apk add --no-cache bash jq ca-certificates \
    && adduser -D -u "$CHAIN_UID" chain \
    && mkdir -p /app/data/nodes /app/data/keystore /app/secrets \
    && chown -R chain:chain /app
COPY --from=build /geth /usr/local/bin/geth

WORKDIR /app
COPY --chown=chain:chain genesis.json lib.sh createAccount.sh init.sh start.sh docker-entrypoint.sh ./
RUN chmod 755 ./*.sh

USER chain
EXPOSE 8545
ENTRYPOINT ["./docker-entrypoint.sh"]
