// One-time setup: everything `npm run start` needs, in one command (`npm run setup`).
// Uses Node built-ins only, so it runs before `npm install`. Every step skips itself
// when it is already done, so the script can be rerun safely.
//
// Steps: check the tools, .env, Neo4j (Docker), backend venv + packages, ATT&CK and
// Attack Flow import, local models (Ollama), frontend packages.
//   npm run setup               the normal run
//   npm run setup -- --reimport  import the data again even if Neo4j already has it

import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const BACKEND = join(ROOT, "backend");
const FRONTEND = join(ROOT, "frontend");
const WINDOWS = process.platform === "win32";
const VENV_PYTHON = WINDOWS
  ? join(BACKEND, ".venv", "Scripts", "python.exe")
  : join(BACKEND, ".venv", "bin", "python");
const MODELS = ["qwen3:4b-instruct-2507-q4_K_M", "qwen3-embedding:0.6b"];
const REIMPORT = process.argv.includes("--reimport");

function step(title) {
  console.log(`\n=== ${title}`);
}

function fail(message) {
  console.error(`\nERROR: ${message}`);
  process.exit(1);
}

// npm is a .cmd script on Windows, which Node only starts through a shell; everything else
// runs without one, so arguments (e.g. the multi-line Python snippet) are passed as they are.
// The npm arguments are fixed words, so joining them into one command line is safe
function needsShell(command) {
  return WINDOWS && command === "npm";
}

/** Run a command with inherited output; stop the setup if it fails. */
function run(command, args, cwd = ROOT) {
  const result = needsShell(command)
    ? spawnSync([command, ...args].join(" "), { cwd, stdio: "inherit", shell: true })
    : spawnSync(command, args, { cwd, stdio: "inherit" });
  if (result.status !== 0) {
    fail(`'${command} ${args.join(" ")}' failed (exit code ${result.status ?? "?"})`);
  }
}

/** Run a command quietly; return its output, or null if it could not run or failed. */
function probe(command, args, cwd = ROOT) {
  const result = needsShell(command)
    ? spawnSync([command, ...args].join(" "), { cwd, encoding: "utf8", shell: true })
    : spawnSync(command, args, { cwd, encoding: "utf8" });
  return result.status === 0 ? `${result.stdout}${result.stderr}`.trim() : null;
}

function findPython() {
  for (const [command, args] of [["py", ["-3"]], ["python", []], ["python3", []]]) {
    const version = probe(command, [...args, "--version"]);
    const match = version?.match(/Python (\d+)\.(\d+)/);
    if (match && (Number(match[1]) > 3 || (Number(match[1]) === 3 && Number(match[2]) >= 11))) {
      return [command, args];
    }
  }
  return null;
}

function sleep(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

// Counts of the imported nodes, through the backend's own connection settings
const COUNT_NODES = [
  "from app.db import get_driver",
  "with get_driver() as d, d.session() as s:",
  "    t = s.run('MATCH (n:Technique) RETURN count(n) AS c').single()['c']",
  "    f = s.run('MATCH (n:Flow) RETURN count(n) AS c').single()['c']",
  "print(t, f)",
].join("\n");

// --- 1. Tools ---------------------------------------------------------------------------
step("1/7 Checking the required tools");
const python = findPython();
if (!python) fail("Python 3.11 or newer was not found (python.org).");
if (probe("docker", ["--version"]) === null) fail("Docker was not found (docker.com).");
if (probe("docker", ["info"]) === null) fail("Docker is installed but not running: start Docker Desktop.");
if (probe("ollama", ["--version"]) === null) fail("Ollama was not found (ollama.com).");
console.log("Python, Docker and Ollama found.");

// --- 2. .env ----------------------------------------------------------------------------
step("2/7 Configuration (.env)");
if (existsSync(join(ROOT, ".env"))) {
  console.log(".env already exists, left unchanged.");
} else {
  copyFileSync(join(ROOT, ".env.example"), join(ROOT, ".env"));
  console.log(".env created from .env.example.");
}

// --- 3. Neo4j ---------------------------------------------------------------------------
step("3/7 Starting Neo4j (Docker)");
run("docker", ["compose", "up", "-d"]);

// --- 4. Backend -------------------------------------------------------------------------
step("4/7 Backend: virtual environment and packages");
if (existsSync(VENV_PYTHON)) {
  console.log("backend/.venv already exists.");
} else {
  run(python[0], [...python[1], "-m", "venv", ".venv"], BACKEND);
}
run(VENV_PYTHON, ["-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-e", ".[dev]"], BACKEND);

// --- 5. Data ----------------------------------------------------------------------------
step("5/7 Data: MITRE ATT&CK and Attack Flow");
let counts = null;
for (let attempt = 1; attempt <= 30 && counts === null; attempt++) {
  counts = probe(VENV_PYTHON, ["-c", COUNT_NODES], BACKEND);
  if (counts === null) {
    if (attempt === 1) console.log("Waiting for Neo4j to accept connections...");
    sleep(2000);
  }
}
if (counts === null) fail("Neo4j did not become reachable in 60 s (check: docker compose logs neo4j).");
const [techniques, flows] = counts.split(/\s+/).map(Number);
if (!REIMPORT && techniques > 0 && flows > 0) {
  console.log(`Already imported (${techniques} techniques, ${flows} incidents); skipped.`);
} else {
  run(VENV_PYTHON, ["-m", "app.ingest.attack_import"], BACKEND);
  run(VENV_PYTHON, ["-m", "app.ingest.attack_flow_import"], BACKEND);
}

// --- 6. Models --------------------------------------------------------------------------
step("6/7 Local models (Ollama)");
const installed = probe("ollama", ["list"]);
if (installed === null) fail("Ollama is installed but not running: start the Ollama app.");
for (const model of MODELS) {
  if (installed.includes(model)) {
    console.log(`${model} already downloaded.`);
  } else {
    run("ollama", ["pull", model]);
  }
}

// --- 7. Frontend ------------------------------------------------------------------------
step("7/7 Frontend packages");
run("npm", ["install"], FRONTEND);

console.log(`
Setup finished. Start the application from the frontend/ folder:
  npm run start      -> http://127.0.0.1:5173
On the first start the backend computes the search embeddings (about 30-45 minutes on a CPU);
later starts are fast.`);
