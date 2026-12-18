import assert from "node:assert/strict";
import test from "node:test";
import { readJson, statusError } from "./http.ts";

test("a failed load names the recovery and hides the status code pile", () => {
  const library = statusError("Library", 500);
  assert.match(library, /Library didn't load/);
  assert.match(library, /try again/i);
  assert.doesNotMatch(library, /500/);
  assert.match(statusError("Models", 404), /isn't available/);
  assert.match(statusError("Balances", 401), /HTTP 401/);
});

test("an HTML body does not surface markup", async () => {
  const res = new Response("<!doctype html><html><body>nope</body></html>", {
    status: 200,
    headers: { "content-type": "text/html" },
  });
  const body = await readJson(res);
  assert.equal(body.ok, false);
  assert.equal(typeof body.error, "string");
  assert.doesNotMatch(String(body.error), /doctype/i);
  assert.match(String(body.error), /didn't load/);
});
