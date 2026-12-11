import assert from "node:assert/strict";
import test from "node:test";
import { attachToSlot, bindSlotAttach } from "./slotAttach.ts";
import type { LibraryItem } from "./types.ts";

function still(path: string): LibraryItem {
  return {
    id: "uploads:resolve/playhead.png",
    name: "playhead.png",
    source: "uploads",
    kind: "image",
    path,
    url: "/library/file?source=uploads&rel=resolve/playhead.png",
  };
}

test("a pulled still attaches on the card slot, the same path as an upload", () => {
  const calls: string[] = [];
  bindSlotAttach((slot, item) => {
    calls.push(`${slot}:${item.path}`);
    return slot === "first" || slot === "last" || slot === "source";
  });
  const item = still("C:/AIMS/data/uploads/resolve/playhead.png");
  assert.equal(attachToSlot("first", item), true);
  assert.equal(attachToSlot("last", item), true);
  assert.equal(attachToSlot("source", item), true);
  assert.deepEqual(calls, [
    `first:${item.path}`,
    `last:${item.path}`,
    `source:${item.path}`,
  ]);
  bindSlotAttach(() => false);
  assert.equal(attachToSlot("first", item), false);
  bindSlotAttach(null);
  assert.equal(attachToSlot("first", item), false);
});
