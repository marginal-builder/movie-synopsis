# movie-synopsis-sidecar

The Node sidecar that makes [PGlite](https://github.com/electric-sql/pglite) —
Postgres compiled to WebAssembly — usable from Python over the standard
PostgreSQL wire protocol.

## How it works

`server.mjs`:

1. Opens a PGlite database (persisted to `PGLITE_DATA_DIR`, default
   `sidecar/../data/db`) with the pgvector extension.
2. Starts a `PGLiteSocketServer` bound to a Unix socket
   (`PGLITE_SOCKET` or a per-PID path under the OS temp dir).
3. Prints `READY <socket-path>` on stdout, which the Python driver
   (`movie_synopsis.db.PgDb`) waits for before connecting.

The Python driver owns lifecycle: it spawns the process, reads the socket path,
connects with psycopg, and cleans up the socket directory on shutdown.

## Running

The Python package spawns this automatically via `subprocess`. To run it by hand:

```sh
npm install
PGLITE_DATA_DIR=/tmp/pglite node server.mjs
```

## Requirements

- Node >= 20 (PGlite's WebAssembly build).
- The socket file is removed on shutdown; a stale socket from a hard kill is
  unlinked on startup.

## Version pins

See `package.json`. Pinned deps: `@electric-sql/pglite`, `@electric-sql/pglite-pgvector`,
`@electric-sql/pglite-socket`.
