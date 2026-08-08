# Hosted MCP operations

The reference deployment runs behind an existing HTTPS reverse proxy:

```text
MCP client -> https://bigfivekiller.online/mcp/pubassure
           -> reverse proxy
           -> pubassure-mcp on 0.0.0.0:8522
```

## Service properties

- Stateless request processing.
- No authentication for the initial public, read-only tool set.
- No submission, manuscript, or provenance persistence.
- Four-megabyte request limit.
- Host-header allowlist.
- No request-body logging.
- Health check at the private backend path `/healthz`.
- MCP endpoint `/mcp/pubassure` supports POST; GET returns 405 because this service does
  not expose a subscription stream.

## Run locally

```bash
PUBASSURE_ALLOWED_HOSTS=localhost,127.0.0.1 \
  pubassure-mcp --host 0.0.0.0 --port 8522 --challenge-dir challenges
```

## Production checks

1. Run unit and protocol tests.
2. Start the backend and verify `/healthz` directly.
3. Add the exact `/mcp/pubassure` route to the HTTPS reverse proxy.
4. Verify `server/discover`, `tools/list`, and one public tool call through the
   public hostname.
5. Confirm that request bodies do not appear in service or proxy logs.
6. Rate-limit by `Mcp-Method` and `Mcp-Name` headers at the edge when traffic
   warrants it.

The initial public server is suitable for demonstrations and voluntary
self-reporting. Before accepting high-volume or confidential workloads, add
independent security review, explicit retention guarantees, abuse controls, and
authentication.
