import type { LibraryItem } from "./types";

type AttachFn = (slot: string, item: LibraryItem) => boolean | void;

let attachFn: AttachFn | null = null;

/** App keeps this pointed at tryAttachSlot, the same path an upload or Library drop uses. */
export function bindSlotAttach(fn: AttachFn | null) {
  attachFn = fn;
}

export function attachToSlot(slot: string, item: LibraryItem): boolean {
  if (!attachFn) return false;
  return attachFn(slot, item) !== false;
}
