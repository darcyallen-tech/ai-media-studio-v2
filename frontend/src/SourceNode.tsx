import { useState, type DragEvent } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { isAudioPath, isVideoPath } from "./media";
import ResizableMedia from "./ResizableMedia";
import NodeClose from "./NodeClose";
import { openLightbox } from "./lightbox";
import { peekLibraryDrag, slotAccepts, slotNeedLabel } from "./libraryDrag";
import { filesFromDataTransfer, isOsFileDrag } from "./osImport";
import { readJson } from "./http";
import { attachToSlot } from "./slotAttach";
import { toast } from "./toast";
import {
  hasLibraryPayload,
  parseLibraryPayload,
  type LibraryItem,
  type SlotAccept,
  type SourceNodeData,
} from "./types";

export type SourceFlowNode = Node<SourceNodeData, "source" | "first" | "last">;

function itemFromEvent(event: DragEvent): LibraryItem | null {
  return peekLibraryDrag() || parseLibraryPayload(event.dataTransfer);
}

export default function SourceNode({ id, data }: NodeProps<SourceFlowNode>) {
  const item = data.item;
  const title = data.title || "Source";
  const accept: SlotAccept = data.accept || "any";
  const [hover, setHover] = useState<"ok" | "bad" | null>(null);
  const [pulling, setPulling] = useState<"selection" | "frame" | null>(null);
  const [pullNote, setPullNote] = useState<{ text: string; error: boolean } | null>(null);

  async function pullFromResolve(mode: "selection" | "frame") {
    if (data.locked || pulling) return;
    setPulling(mode);
    setPullNote(null);
    try {
      const res = await fetch("/resolve/pull", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode }),
      });
      const body = await readJson(res);
      const message = String(body.message || body.detail || body.error || "Pull from Resolve failed.");
      if (!res.ok || body.ok === false) {
        setPullNote({ text: message, error: true });
        toast(message, true);
        return;
      }
      const items = Array.isArray(body.items) ? (body.items as LibraryItem[]) : [];
      const match = items.find((row) => slotAccepts(accept, row)) || null;
      const note = typeof body.note === "string" ? body.note.trim() : "";
      if (!match) {
        const kind = items[0]?.kind ? ` (${items[0].kind})` : "";
        const text = items.length
          ? `Pulled “${items[0].name}”${kind}, but ${slotNeedLabel(accept).toLowerCase()}. It’s in the Library.`
          : message;
        setPullNote({ text, error: true });
        toast(text, true);
        return;
      }
      // Node data callbacks are filled in later by an effect, so a card that
      // was just added still has a no-op onAttach. Uploads and Library drops
      // attach by slot id; do that here too.
      if (!attachToSlot(id, match)) {
        const text = "Saved to the Library, but this card didn't take it.";
        setPullNote({ text, error: true });
        toast(text, true);
        return;
      }
      const extra =
        items.length > 1
          ? ` ${items.length - 1} more ${items.length === 2 ? "clip is" : "clips are"} in the Library.`
          : "";
      const text = [message, note, extra.trim()].filter(Boolean).join(" ");
      setPullNote({ text, error: false });
      toast(text);
    } catch (err: unknown) {
      const text = err instanceof Error ? err.message : "Pull from Resolve failed.";
      setPullNote({ text, error: true });
      toast(text, true);
    } finally {
      setPulling(null);
    }
  }

  function incomingItem(event: DragEvent): LibraryItem | null {
    return peekLibraryDrag() || (hasLibraryPayload(event.dataTransfer) ? peekLibraryDrag() : null);
  }

  function allowDrop(event: DragEvent) {
    if (data.locked) return false;
    if (isOsFileDrag(event.dataTransfer) && !peekLibraryDrag()) {
      event.preventDefault();
      event.stopPropagation();
      event.dataTransfer.dropEffect = "copy";
      return true;
    }
    const incoming = peekLibraryDrag() || (hasLibraryPayload(event.dataTransfer) ? true : null);
    if (!incoming) return false;
    event.preventDefault();
    event.stopPropagation();
    const itemNow = peekLibraryDrag();
    const ok = itemNow ? slotAccepts(accept, itemNow) : true;
    event.dataTransfer.dropEffect = ok ? "copy" : "none";
    return true;
  }

  function onDragEnter(event: DragEvent) {
    if (!allowDrop(event)) return;
    const next = incomingItem(event);
    setHover(next && !slotAccepts(accept, next) ? "bad" : "ok");
  }

  function onDragOver(event: DragEvent) {
    if (!allowDrop(event)) return;
    const next = peekLibraryDrag();
    setHover(next && !slotAccepts(accept, next) ? "bad" : "ok");
  }

  function onDragLeave(event: DragEvent) {
    const next = event.relatedTarget as globalThis.Node | null;
    if (next && event.currentTarget.contains(next)) return;
    setHover(null);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    event.stopPropagation();
    setHover(null);
    if (isOsFileDrag(event.dataTransfer) && !peekLibraryDrag()) {
      const files = filesFromDataTransfer(event.dataTransfer);
      if (files.length && data.onOsFiles) {
        data.onOsFiles(files);
        return;
      }
    }
    const dragged = itemFromEvent(event);
    if (!dragged) return;
    if (!slotAccepts(accept, dragged)) {
      toast(slotNeedLabel(accept), true);
      return;
    }
    data.onAttach(dragged);
  }

  const hint =
    accept === "video"
      ? "Drop a video or open Library"
      : accept === "image"
        ? "Drop a still or open Library"
        : "Drop media or open Library";

  const cls =
    hover === "ok"
      ? "studio-node source-node drop-hot"
      : hover === "bad"
        ? "studio-node source-node drop-bad"
        : "studio-node source-node";

  return (
    <div
      className={cls}
      data-drop-slot={id}
      data-drop-accept={accept}
      onDragEnter={onDragEnter}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      <div className="node-header">
        <span>{title}</span>
        <NodeClose onClose={data.onClose} />
      </div>
      <div className="node-body nodrag nopan">
        {item ? (
          <>
            <ResizableMedia id={`source-${id}`} minHeight={100} defaultHeight={140} className="source-preview">
            <div
              onDoubleClick={() => {
                const src = item.url || item.thumb_url;
                if (!src) return;
                const kind =
                  item.kind === "video" || isVideoPath(src)
                    ? "video"
                    : item.kind === "audio" || isAudioPath(src)
                      ? "audio"
                      : "image";
                openLightbox({ src, kind, title: item.name });
              }}
            >
              {item.kind === "video" || isVideoPath(item.url) ? (
                <video src={item.url} muted draggable={false} />
              ) : item.kind === "audio" || isAudioPath(item.url) ? (
                <div className="source-empty">{item.name}</div>
              ) : (
                <img src={item.thumb_url || item.url} alt={item.name} draggable={false} />
              )}
            </div>
            </ResizableMedia>
            <p className="hint" title={item.path}>
              {item.name}
            </p>
            {data.locked ? (
              <p className="hint">Locked to this pin still</p>
            ) : (
              <button type="button" className="ghost nodrag" onClick={data.onClear}>
                Clear
              </button>
            )}
          </>
        ) : (
          <div
            className="source-empty nodrag"
            role="button"
            tabIndex={0}
            onClick={data.onOpenLibrary}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") data.onOpenLibrary();
            }}
          >
            {hint}
          </div>
        )}
        {data.locked ? null : (
          <div className="source-pull">
            <p className="hint">Pull from Resolve</p>
            <div className="source-pull-row">
              <button
                type="button"
                className="ghost nodrag"
                disabled={pulling !== null}
                title="Use the clips selected on the Resolve timeline. If nothing is selected, the clip under the playhead is used."
                onClick={() => void pullFromResolve("selection")}
              >
                {pulling === "selection" ? "Pulling…" : "Selected clip"}
              </button>
              <button
                type="button"
                className="ghost nodrag"
                disabled={pulling !== null}
                title="Grab the frame at the Resolve playhead as a still."
                onClick={() => void pullFromResolve("frame")}
              >
                {pulling === "frame" ? "Grabbing…" : "Playhead frame"}
              </button>
            </div>
            {pullNote ? (
              <p className={pullNote.error ? "hint warn" : "hint"}>{pullNote.text}</p>
            ) : null}
          </div>
        )}
      </div>
      <Handle type="source" position={Position.Right} className="node-handle" />
    </div>
  );
}
