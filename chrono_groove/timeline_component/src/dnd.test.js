import assert from "node:assert/strict";
import test from "node:test";

import { nearestSlotCollision, slotIndexFromId } from "./dnd.js";

// Four slots 220px apart: centres at 100 / 320 / 540 / 760, row spanning y 0..300.
const slots = [0, 1, 2, 3].map((index) => ({
  id: `slot:${index}`,
  index,
  centerX: 100 + index * 220,
  top: 0,
  bottom: 300,
}));

function collide(x, y = 150) {
  return nearestSlotCollision(slots, {
    collisionRect: { left: 0, top: 0, width: 10, height: 10 },
    pointerCoordinates: { x, y },
  });
}

test("resolves the slot under the pointer centre", () => {
  assert.deepEqual(collide(320), [{ id: "slot:1" }]);
  assert.deepEqual(collide(540), [{ id: "slot:2" }]);
});

test("snaps to the nearest slot from anywhere in the row", () => {
  assert.deepEqual(collide(325), [{ id: "slot:1" }]);
  assert.deepEqual(collide(200), [{ id: "slot:0" }]);
  assert.deepEqual(collide(430), [{ id: "slot:1" }]);
  assert.deepEqual(collide(440), [{ id: "slot:2" }]);
});

test("tolerates a pointer past either end of the timeline", () => {
  assert.deepEqual(collide(900), [{ id: "slot:3" }]);
  assert.deepEqual(collide(-200), [{ id: "slot:0" }]);
});

test("commits nothing when the drag leaves the row", () => {
  assert.deepEqual(collide(320, 900), []);
  assert.deepEqual(collide(320, -900), []);
});

test("falls back to the dragged rectangle without pointer coordinates", () => {
  assert.deepEqual(
    nearestSlotCollision(slots, { collisionRect: { left: 520, top: 0, width: 20, height: 20 } }),
    [{ id: "slot:2" }],
  );
});

test("returns no collision without slots or a dragged rectangle", () => {
  assert.deepEqual(nearestSlotCollision([], { collisionRect: { left: 0, top: 0, width: 1, height: 1 } }), []);
  assert.deepEqual(nearestSlotCollision(slots, {}), []);
});

test("parses slot ids defensively", () => {
  assert.equal(slotIndexFromId("slot:3"), 3);
  assert.equal(slotIndexFromId("slot:0"), 0);
  assert.equal(slotIndexFromId("new-card"), null);
  assert.equal(slotIndexFromId("slot:abc"), null);
  assert.equal(slotIndexFromId(undefined), null);
});
