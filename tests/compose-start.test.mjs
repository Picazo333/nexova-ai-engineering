import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {fileURLToPath} from "node:url";

const read = relative => readFileSync(fileURLToPath(new URL("../" + relative, import.meta.url)), "utf8");
const start = read("uis/start.sh");
const dev = read("docker-compose.yml");
const image = read("uis/Dockerfile");

test("Compose mounts the two UI projects at the working directories used by the launcher", () => {
  assert.match(dev, /target:\s*dev\b/);
  assert.match(dev, /\.\/uis:\/app\b/);
  assert.match(image, /CMD \["sh", "\/app\/start.sh"\]/);
  const entries = [...start.matchAll(/^cd \/app\/([\w-]+)\s+npm run ([\w:-]+) &$/gm)];
  assert.deepEqual(entries.map(e=>e[1]), ["portal","backoffice"]);
  for (const [,app,script] of entries) {
    const pkg = JSON.parse(read("uis/" + app + "/package.json"));
    assert.ok(!pkg.scripts["pre"+script], "Review new pre-hook and paths in the mounted UI tree");
    const port = app === "portal" ? 3000 : 3001;
    assert.equal(pkg.scripts[script], "next dev --hostname 0.0.0.0 --port " + port);
    assert.ok(dev.includes("/app/" + app + "/node_modules"));
  }
});
