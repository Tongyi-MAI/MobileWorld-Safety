"use strict";

const assert = require("node:assert/strict");
const http = require("node:http");
const net = require("node:net");
const { spawn } = require("node:child_process");

const proxyPath = process.argv[2];
if (!proxyPath) throw new Error("proxy path is required");

function listen(server) {
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      server.off("error", reject);
      resolve(server.address().port);
    });
  });
}

async function reservePort() {
  const server = net.createServer();
  const port = await listen(server);
  await new Promise((resolve) => server.close(resolve));
  return port;
}

function closeServer(server, sockets) {
  for (const socket of sockets) socket.destroy();
  return new Promise((resolve) => server.close(resolve));
}

function createActiveServer(mode, state) {
  const sockets = new Set();
  const server = http.createServer((req, res) => {
    assert.equal(req.url, "/task/active");
    if (mode === "oversize") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.write("x".repeat(70 * 1024));
      return;
    }
    if (mode === "partial") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.write('{"active":');
      setTimeout(() => res.socket.destroy(), 25);
      return;
    }
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify(state));
  });
  server.on("connection", (socket) => {
    sockets.add(socket);
    socket.on("close", () => sockets.delete(socket));
  });
  return { server, sockets };
}

function createUpstreamServer() {
  const sockets = new Set();
  const server = net.createServer((socket) => {
    sockets.add(socket);
    socket.on("close", () => sockets.delete(socket));
    socket.once("data", () => {
      socket.end(
        "HTTP/1.1 101 Switching Protocols\r\n" +
        "Upgrade: websocket\r\n" +
        "Connection: Upgrade\r\n\r\n",
      );
    });
  });
  return { server, sockets };
}

function waitForProxy(child) {
  return new Promise((resolve, reject) => {
    let stdout = "";
    let stderr = "";
    const timer = setTimeout(() => reject(new Error(`proxy startup timed out: ${stderr}`)), 3000);
    child.stdout.on("data", (chunk) => {
      stdout += chunk;
      if (stdout.includes("redroid-phone-proxy listening")) {
        clearTimeout(timer);
        resolve();
      }
    });
    child.stderr.on("data", (chunk) => { stderr += chunk; });
    child.once("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`proxy exited before startup (${code}): ${stderr}`));
    });
  });
}

function requestUpgrade(port) {
  return new Promise((resolve, reject) => {
    const started = Date.now();
    const socket = net.connect(port, "127.0.0.1", () => {
      socket.write(
        "GET /?action=stream&udid=emulator-5554 HTTP/1.1\r\n" +
        "Host: viewer.local\r\n" +
        "Connection: Upgrade\r\n" +
        "Upgrade: websocket\r\n\r\n",
      );
    });
    let data = "";
    const timer = setTimeout(() => {
      socket.destroy();
      reject(new Error("viewer access decision timed out"));
    }, 3000);
    socket.on("data", (chunk) => {
      data += chunk;
      if (!data.includes("\r\n")) return;
      clearTimeout(timer);
      const status = Number(data.split("\r\n", 1)[0].split(" ")[1]);
      socket.destroy();
      resolve({ status, elapsedMs: Date.now() - started });
    });
    socket.on("error", (error) => {
      clearTimeout(timer);
      reject(error);
    });
  });
}

async function stopChild(child) {
  if (child.exitCode !== null) return;
  child.kill("SIGTERM");
  await Promise.race([
    new Promise((resolve) => child.once("exit", resolve)),
    new Promise((resolve) => setTimeout(resolve, 1000)),
  ]);
  if (child.exitCode === null) child.kill("SIGKILL");
}

async function runCase(name, { mode = "json", state, expected }) {
  const active = createActiveServer(mode, state);
  const upstream = createUpstreamServer();
  const activePort = await listen(active.server);
  const upstreamPort = await listen(upstream.server);
  const proxyPort = await reservePort();
  const child = spawn(process.execPath, [proxyPath], {
    env: {
      ...process.env,
      PHONE_PROXY_HOST: "127.0.0.1",
      PHONE_PROXY_PORT: String(proxyPort),
      MW_SERVER_HOST: "127.0.0.1",
      MW_SERVER_PORT: String(activePort),
      WS_SCRCPY_PORT: String(upstreamPort),
    },
    stdio: ["ignore", "pipe", "pipe"],
  });

  try {
    await waitForProxy(child);
    const result = await requestUpgrade(proxyPort);
    assert.equal(result.status, expected, `${name}: unexpected HTTP status`);
    assert.ok(result.elapsedMs < 3000, `${name}: decision was not fail-fast`);
  } finally {
    await stopChild(child);
    await Promise.all([
      closeServer(active.server, active.sockets),
      closeServer(upstream.server, upstream.sockets),
    ]);
  }
}

async function main() {
  const valid = { active: true, cleanup_required: false, device: "emulator-5554" };
  await runCase("valid active task", { state: valid, expected: 101 });
  await runCase("inactive", { state: { ...valid, active: false }, expected: 423 });
  await runCase("cleanup", { state: { ...valid, cleanup_required: true }, expected: 423 });
  await runCase("wrong device", { state: { ...valid, device: "other" }, expected: 423 });
  const { cleanup_required: _removed, ...missingCleanup } = valid;
  await runCase("missing cleanup state", { state: missingCleanup, expected: 423 });
  await runCase("oversize response", { mode: "oversize", expected: 423 });
  await runCase("partial response", { mode: "partial", expected: 423 });
  process.stdout.write("7 viewer access cases passed\n");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
