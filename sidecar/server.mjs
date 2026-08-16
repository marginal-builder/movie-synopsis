import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite-pgvector";
import { PGLiteSocketServer } from "@electric-sql/pglite-socket";
import { mkdirSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const dataDir = process.env.PGLITE_DATA_DIR || join(process.cwd(), "data", "db");
const pid = process.pid;
const port = 5432 + (pid % 1000);
const socketPath =
  process.env.PGLITE_SOCKET || join(tmpdir(), `pglite-${pid}`, `.s.PGSQL.${port}`);

mkdirSync(join(socketPath, ".."), { recursive: true });
mkdirSync(dataDir, { recursive: true });
try {
  unlinkSync(socketPath);
} catch {
  /* stale socket may not exist */
}

const db = await PGlite.create({
  dataDir,
  extensions: { vector },
});

await db.exec("CREATE EXTENSION IF NOT EXISTS vector");

const server = new PGLiteSocketServer({ db, path: socketPath });

try {
  await server.start();
} catch (err) {
  console.error(`ERROR ${err.message}`);
  process.exit(1);
}
console.log(`READY ${socketPath}`);
console.log(`DATADIR ${dataDir}`);

let closing = false;
function shutdown(signal) {
  if (closing) return;
  closing = true;
  server
    .stop()
    .catch(() => {})
    .finally(() => {
      db.close().finally(() => process.exit(0));
    });
  setTimeout(() => process.exit(0), 3000);
}
process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
// If the Python parent dies (even via SIGKILL) its stdin pipe closes; exit so we
// never linger holding PGlite locks that would wedge later processes.
if (process.stdin) {
  process.stdin.resume();
  process.stdin.on("end", () => {
    if (db) {
      shutdown("stdin-EOF");
    } else {
      process.exit(0);
    }
  });
}
