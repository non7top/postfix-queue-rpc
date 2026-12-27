# postfix-queue-rpc

Stateless internal RPC daemon wrapping Postfix `postqueue` and `postsuper`.

Designed to run on the host via `uvx` (using a Unix socket or loopback TCP) so
control planes can list, hold, release, flush, and delete queued messages
without mounting `/var/run/docker.sock` inside HTTP API containers.

## Requirements

- Python 3.12+ (or `uv`)
- Postfix CLI (`postqueue`, `postsuper`) directly on the host or via `POSTFIX_EXEC` (for example `docker exec -i mailu-smtp-1`)

## Quick start

```bash
POSTFIX_EXEC="docker exec -i mailu-smtp-1" \
POSTFIX_QUEUE_UNIX_SOCKET=/run/postfix-queue-rpc/rpc.sock \
uvx postfix-queue-rpc
```

Or bind loopback TCP with bearer authentication:

```bash
POSTFIX_EXEC="docker exec -i mailu-smtp-1" \
POSTFIX_QUEUE_HOST=127.0.0.1 \
POSTFIX_QUEUE_PORT=8010 \
POSTFIX_QUEUE_TOKEN_FILE=/etc/postfix-queue-rpc/token \
uvx postfix-queue-rpc
```

## Endpoints

- `GET /v1/queue` (optional `sender`, `queue_name` query filters) - runs `postqueue -j`
- `POST /v1/queue/hold` (`{"queue_ids": [...]}`) - runs `postsuper -h -`
- `POST /v1/queue/release` (`{"queue_ids": [...]}`) - runs `postsuper -H -` and `postqueue -i <qid>`
- `POST /v1/queue/delete` (`{"queue_ids": [...]}`) - runs `postsuper -d -`
- `POST /v1/queue/flush` (`{"queue_ids": [...]}`) - runs `postqueue -i <qid>`
- `GET /health` - checks `postqueue -p` availability (unauthenticated)

All queue IDs are validated against `^[A-Za-z0-9]+$` before running `subprocess.run` without a shell.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `POSTFIX_EXEC` | `""` | Command prefix before `postqueue`/`postsuper` |
| `POSTFIX_QUEUE_HOST` | `127.0.0.1` | TCP bind address (ignored if Unix socket is set) |
| `POSTFIX_QUEUE_PORT` | `8010` | TCP bind port |
| `POSTFIX_QUEUE_UNIX_SOCKET` | `""` | Optional Unix domain socket path |
| `POSTFIX_QUEUE_TOKEN` / `POSTFIX_QUEUE_TOKEN_FILE` | `""` | Optional bearer token for `/v1/*` routes |
| `POSTFIX_QUEUE_TIMEOUT` | `60` | Subprocess timeout in seconds |

## Verifying release artifacts

```bash
gh attestation verify postfix_queue_rpc-*.whl --repo non7top/postfix-queue-rpc
cosign verify-blob --bundle SHA256SUMS.cosign.bundle \
  --certificate-identity-regexp '^https://github\.com/non7top/postfix-queue-rpc/\.github/workflows/release\.yml@.+$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  SHA256SUMS
```

## Development

All checks run inside a disposable container via [Makefile](Makefile):

```bash
make lint
make test
make uvx-check
make package
```
