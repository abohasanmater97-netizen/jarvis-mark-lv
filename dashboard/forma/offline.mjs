import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
const dir = process.argv[2] ?? "dist";
const files = readdirSync(dir, { recursive: true, withFileTypes: true })
  .filter((f) => f.isFile() && f.name !== "sw.js")
  .map((f) =>
    (f.parentPath.replaceAll("\\", "/") + "/" + f.name).slice(dir.length + 1),
  )
  .sort();
const version = createHash("sha256").update(readFileSync("worker.js"));
for (const file of files)
  version.update(file).update(readFileSync(dir + "/" + file));
writeFileSync(
  dir + "/sw.js",
  "const version=" +
    JSON.stringify(version.digest("hex")) +
    ",files=" +
    JSON.stringify(files) +
    ";\n" +
    readFileSync("worker.js", "utf8"),
);
