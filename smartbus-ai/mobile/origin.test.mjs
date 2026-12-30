import { test } from "node:test";
import assert from "node:assert/strict";
import { serverOrigin } from "./origin.mjs";

test("Only accept HTTPS origins", () => {
  assert.equal(serverOrigin(" https://bus.example:8443/ "), "https://bus.example:8443");
  for (const value of ["http://bus.example", "https://a@b", "https://a/path", "https://a?x", "https://a:99999"])
    assert.throws(() => serverOrigin(value));
});
