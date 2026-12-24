/**
 * A coordinator whose store cannot be read does not start.
 *
 * Up to 0.3.5 it started with no workspaces and reported nothing, so a store
 * that was down looked like a new system: work the store held was answered
 * with "Unknown workspace".
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { Coordinator, MemoryStore, StoreLoadError } from "../src/index.js";
import type { Store, WorkspaceRecord } from "../src/index.js";

class UnreadableStore extends MemoryStore {
  override load(): WorkspaceRecord[] {
    throw new Error("disk I/O error");
  }
}

test("a store that cannot be read stops the coordinator", () => {
  assert.throws(
    () => new Coordinator({ store: new UnreadableStore() }),
    (err: unknown) => {
      assert.ok(err instanceof StoreLoadError);
      assert.match(err.message, /did not start: disk I\/O error/);
      assert.equal((err.cause as Error).message, "disk I/O error");
      return true;
    },
  );
});

test("an asynchronous store that cannot be read rejects start(), and nothing else", async () => {
  const unhandled: unknown[] = [];
  const note = (reason: unknown) => { unhandled.push(reason); };
  process.on("unhandledRejection", note);
  try {
    // The constructor sees a promise and leaves the reading to start().
    const store = {
      load: () => Promise.reject(new Error("connection refused")),
      save: () => {},
    } as unknown as Store;
    const coord = new Coordinator({ store });
    // Unhandled rejections are reported between turns, so one passes here.
    await new Promise((resolve) => setImmediate(resolve));
    await assert.rejects(coord.start(), StoreLoadError);
    assert.deepEqual(unhandled, []);
  } finally {
    process.off("unhandledRejection", note);
  }
});

test("StoreLoadError is matched by name, as StoreConflictError is", () => {
  // Each entry point of the package carries its own copy of the class.
  const fromAnotherEntryPoint = Object.assign(new Error("the store could not be read"), { name: "StoreLoadError" });
  assert.ok(fromAnotherEntryPoint instanceof StoreLoadError);
  assert.ok(!(new Error("something else") instanceof StoreLoadError));
});

test("an empty store still starts an empty coordinator", () => {
  assert.equal(new Coordinator({ store: new MemoryStore() }).workspaces.size, 0);
});
