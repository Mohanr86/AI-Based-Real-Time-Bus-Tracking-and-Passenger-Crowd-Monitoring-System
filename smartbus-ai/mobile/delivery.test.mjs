import assert from "node:assert/strict";
import test from "node:test";
import { enqueue, deliver } from "./delivery.mjs";
test("only recent fixes from this bus are eligible", () => {
  const queue = [
    { bus: 2, ts: 400 },
    { bus: 1, ts: 1 },
    { bus: 1, ts: 390 },
  ];
  assert.deepEqual(
    enqueue(queue, { bus: 1, ts: 400 }, 400).map((p) => p.ts),
    [390, 400],
  );
});
test("network failures retain unsent packets and duplicate rejection permits recovery", async () => {
  let saved = [1, 2, 3];
  const save = (q) => {
    saved = q;
  };
  await assert.rejects(
    deliver(
      saved,
      async (n) => {
        if (n === 2) throw Error("offline");
      },
      save,
    ),
  );
  assert.deepEqual(saved, [2, 3]);
  await deliver(
    saved,
    async (n) => {
      if (n === 2) throw Object.assign(Error("duplicate"), { status: 409 });
    },
    save,
  );
  assert.deepEqual(saved, []);
});
