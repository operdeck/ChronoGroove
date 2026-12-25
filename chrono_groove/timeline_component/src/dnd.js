// Pure helpers for the timeline drag interaction, kept free of React so their
// behaviour can be exercised directly.

export const DROP_GAP = "calc(var(--timeline-card-width, 220px) * 0.45)";

export function slotIndexFromId(id) {
  const value = String(id || "");
  if (!value.startsWith("slot:")) return null;
  const index = Number(value.slice(5));
  return Number.isInteger(index) ? index : null;
}

export function measureSlots(nodes) {
  return Array.from(nodes).map((node) => {
    const rect = node.getBoundingClientRect();
    const index = Number(node.dataset.slotIndex);
    return {
      id: `slot:${index}`,
      index,
      centerX: rect.left + rect.width / 2,
      top: rect.top,
      bottom: rect.bottom,
    };
  });
}

// Pick the nearest slot instead of demanding the pointer inside its narrow box.
// The slots are measured once when the drag starts, so the gap that opens around
// the active slot cannot feed back into the choice and make the highlight jump.
// Dragging above or below the row still returns nothing, so a drag keeps an
// escape hatch and a sloppy drop outside the timeline commits no position.
export function nearestSlotCollision(slots, { collisionRect, pointerCoordinates } = {}) {
  if (!slots.length || !collisionRect) return [];
  const x = pointerCoordinates ? pointerCoordinates.x : collisionRect.left + collisionRect.width / 2;
  const y = pointerCoordinates ? pointerCoordinates.y : collisionRect.top + collisionRect.height / 2;
  const top = Math.min(...slots.map((slot) => slot.top));
  const bottom = Math.max(...slots.map((slot) => slot.bottom));
  const slack = Math.max(56, (bottom - top) * 0.6);
  if (y < top - slack || y > bottom + slack) return [];
  let nearest = null;
  for (const slot of slots) {
    const distance = Math.abs(x - slot.centerX);
    if (!nearest || distance < nearest.distance) nearest = { id: slot.id, distance };
  }
  return nearest ? [{ id: nearest.id }] : [];
}
