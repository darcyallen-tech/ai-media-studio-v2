import { useEffect, useState } from "react";
import type { GenerateResponse } from "./types";

type FalRow = {
  endpoint_id: string;
  name: string;
  category: string;
  description: string;
};

type FalField = {
  name: string;
  kind: string;
  required: boolean;
  enum: Array<string | number | boolean>;
  default: unknown;
  description: string;
  minimum?: number | null;
  maximum?: number | null;
};

type Props = {
  prompt: string;
  sourcePath?: string;
  sourceKind?: string;
  onGenerated: (body: GenerateResponse) => void;
};

function fieldDefault(field: FalField, prompt: string): string {
  if (field.name === "prompt" || field.name === "text" || field.name === "instruction") {
    return prompt;
  }
  if (field.default == null || field.default === "") return "";
  if (typeof field.default === "boolean") return field.default ? "true" : "false";
  return String(field.default);
}

export default function FalBrowser({
  prompt,
  sourcePath,
  sourceKind,
  onGenerated,
}: Props) {
  const [categories, setCategories] = useState<string[]>([]);
  const [category, setCategory] = useState("");
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState<FalRow[]>([]);
  const [matched, setMatched] = useState(0);
  const [listError, setListError] = useState<string | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [endpoint, setEndpoint] = useState("");
  const [fields, setFields] = useState<FalField[]>([]);
  const [values, setValues] = useState<Record<string, string>>({});
  const [schemaError, setSchemaError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  useEffect(() => {
    const ac = new AbortController();
    const handle = window.setTimeout(() => {
      setLoadingList(true);
      setListError(null);
      const qs = new URLSearchParams();
      if (query.trim()) qs.set("q", query.trim());
      if (category) qs.set("category", category);
      fetch(`/fal/models?${qs}`, { signal: ac.signal })
        .then(async (res) => {
          const body = (await res.json()) as {
            models?: FalRow[];
            categories?: string[];
            matched?: number;
            detail?: string;
          };
          if (!res.ok) throw new Error(body.detail || `Catalog ${res.status}`);
          setRows(Array.isArray(body.models) ? body.models : []);
          setMatched(Number(body.matched) || 0);
          if (Array.isArray(body.categories) && body.categories.length) {
            setCategories(body.categories);
          }
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setListError(err instanceof Error ? err.message : "Could not load Fal models.");
          setRows([]);
        })
        .finally(() => setLoadingList(false));
    }, 250);
    return () => {
      ac.abort();
      window.clearTimeout(handle);
    };
  }, [query, category]);

  useEffect(() => {
    if (!endpoint) {
      setFields([]);
      setValues({});
      return;
    }
    const ac = new AbortController();
    setSchemaError(null);
    const qs = new URLSearchParams({ endpoint_id: endpoint });
    fetch(`/fal/models/schema?${qs}`, { signal: ac.signal })
      .then(async (res) => {
        const body = (await res.json()) as { fields?: FalField[]; detail?: string };
        if (!res.ok) throw new Error(body.detail || `Schema ${res.status}`);
        const next = Array.isArray(body.fields) ? body.fields : [];
        setFields(next);
        const seeded: Record<string, string> = {};
        for (const field of next) {
          seeded[field.name] = fieldDefault(field, prompt);
        }
        setValues(seeded);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setSchemaError(err instanceof Error ? err.message : "Could not load this model's form.");
        setFields([]);
      });
    return () => ac.abort();
  }, [endpoint, prompt]);

  function usesAttached(field: FalField): boolean {
    if (!sourcePath) return false;
    const image =
      sourceKind !== "video" &&
      sourceKind !== "audio" &&
      (field.name === "image_url" ||
        field.name === "start_image_url" ||
        field.name === "image_urls");
    const video =
      sourceKind === "video" &&
      (field.name === "video_url" || field.name === "reference_video_urls");
    return image || video;
  }

  async function onRun() {
    if (!endpoint || running) return;
    setRunning(true);
    setRunError(null);
    const arguments_: Record<string, unknown> = {};
    const files: Record<string, string | string[]> = {};
    for (const field of fields) {
      if (field.name === "prompt" || field.name === "text") {
        if (prompt.trim()) arguments_[field.name] = prompt.trim();
        continue;
      }
      if (usesAttached(field) && sourcePath) {
        files[field.name] = field.kind === "urls" ? [sourcePath] : sourcePath;
        continue;
      }
      const raw = values[field.name] ?? "";
      if (!String(raw).trim()) continue;
      if (field.kind === "boolean") {
        arguments_[field.name] = raw === "true";
      } else if (field.kind === "integer") {
        arguments_[field.name] = Number.parseInt(raw, 10);
      } else if (field.kind === "number") {
        arguments_[field.name] = Number(raw);
      } else if (field.kind === "file" || field.kind === "urls") {
        const looksLocal = !raw.startsWith("http");
        if (looksLocal) {
          files[field.name] = field.kind === "urls" ? raw.split(/[\n,]/).map((p) => p.trim()).filter(Boolean) : raw.trim();
        } else {
          arguments_[field.name] = field.kind === "urls" ? raw : raw.trim();
        }
      } else {
        arguments_[field.name] = raw;
      }
    }
    try {
      const res = await fetch("/fal/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ endpoint_id: endpoint, arguments: arguments_, files }),
      });
      const body = (await res.json()) as GenerateResponse & { detail?: string };
      if (!res.ok || !body.ok) {
        setRunError(
          body.error ||
            (typeof body.detail === "string" ? body.detail : null) ||
            "Fal run failed.",
        );
        return;
      }
      onGenerated(body);
    } catch (err: unknown) {
      setRunError(err instanceof Error ? err.message : "Fal run failed.");
    } finally {
      setRunning(false);
    }
  }

  async function onRefresh() {
    setLoadingList(true);
    setListError(null);
    try {
      const res = await fetch("/fal/models/refresh", { method: "POST" });
      const body = (await res.json()) as { models?: FalRow[]; categories?: string[]; detail?: string; matched?: number };
      if (!res.ok) throw new Error(body.detail || `Refresh ${res.status}`);
      setRows(Array.isArray(body.models) ? body.models : []);
      setMatched(Number(body.matched) || 0);
      if (Array.isArray(body.categories)) setCategories(body.categories);
    } catch (err: unknown) {
      setListError(err instanceof Error ? err.message : "Refresh failed.");
    } finally {
      setLoadingList(false);
    }
  }

  return (
    <div className="fal-browser">
      <p className="hint">
        Curated models stay the default. This list is the full Fal catalog, cached on this computer.
        The first open can take a moment while it downloads.
      </p>
      <label className="field-label" htmlFor="fal-q">
        Search
      </label>
      <input
        id="fal-q"
        className="model nodrag"
        value={query}
        placeholder="Name or endpoint"
        onChange={(e) => setQuery(e.target.value)}
      />
      <label className="field-label" htmlFor="fal-cat">
        Category
      </label>
      <select
        id="fal-cat"
        className="model nodrag"
        value={category}
        onChange={(e) => setCategory(e.target.value)}
      >
        <option value="">All categories</option>
        {categories.map((item) => (
          <option key={item} value={item}>
            {item}
          </option>
        ))}
      </select>
      <div className="pills">
        <button type="button" className="pill modality nodrag" onClick={() => void onRefresh()}>
          Refresh catalog
        </button>
      </div>
      {listError ? <p className="hint warn">{listError}</p> : null}
      <label className="field-label" htmlFor="fal-model">
        Fal model {loadingList ? "(loading…)" : matched ? `(${matched} match${matched === 1 ? "" : "es"}, showing ${rows.length})` : ""}
      </label>
      <select
        id="fal-model"
        className="model nodrag"
        value={endpoint}
        onChange={(e) => setEndpoint(e.target.value)}
      >
        <option value="">{rows.length ? "Pick a model…" : "No matches"}</option>
        {rows.map((row) => (
          <option key={row.endpoint_id} value={row.endpoint_id}>
            {row.name} — {row.endpoint_id}
          </option>
        ))}
      </select>
      {rows.find((row) => row.endpoint_id === endpoint)?.description ? (
        <p className="hint">{rows.find((row) => row.endpoint_id === endpoint)?.description}</p>
      ) : null}
      {schemaError ? <p className="hint warn">{schemaError}</p> : null}
      {fields.filter((field) => field.name !== "prompt" && field.name !== "text").map((field) => (
        <div key={field.name}>
          <label className="field-label" htmlFor={`fal-${field.name}`}>
            {field.name}
            {field.required ? " *" : ""}
          </label>
          {usesAttached(field) ? (
            <p className="hint">Uses the file already on this node.</p>
          ) : field.kind === "boolean" ? (
            <select
              id={`fal-${field.name}`}
              className="model nodrag"
              value={values[field.name] ?? "false"}
              onChange={(e) => setValues((cur) => ({ ...cur, [field.name]: e.target.value }))}
            >
              <option value="false">No</option>
              <option value="true">Yes</option>
            </select>
          ) : field.kind === "select" ? (
            <select
              id={`fal-${field.name}`}
              className="model nodrag"
              value={values[field.name] ?? ""}
              onChange={(e) => setValues((cur) => ({ ...cur, [field.name]: e.target.value }))}
            >
              <option value="">(model default)</option>
              {field.enum.map((item) => (
                <option key={String(item)} value={String(item)}>
                  {String(item)}
                </option>
              ))}
            </select>
          ) : field.kind === "json" || field.kind === "urls" || field.name === "prompt" || field.name === "text" ? (
            <textarea
              id={`fal-${field.name}`}
              className="prompt nodrag"
              rows={field.name === "prompt" || field.name === "text" ? 4 : 2}
              value={values[field.name] ?? ""}
              onChange={(e) => setValues((cur) => ({ ...cur, [field.name]: e.target.value }))}
            />
          ) : (
            <input
              id={`fal-${field.name}`}
              className="model nodrag"
              type={field.kind === "integer" || field.kind === "number" ? "number" : "text"}
              value={values[field.name] ?? ""}
              onChange={(e) => setValues((cur) => ({ ...cur, [field.name]: e.target.value }))}
            />
          )}
          {field.description ? <p className="hint">{field.description}</p> : null}
        </div>
      ))}
      {runError ? <p className="hint warn">{runError}</p> : null}
      <button
        type="button"
        className="generate nodrag"
        disabled={!endpoint || running}
        onClick={() => void onRun()}
      >
        {running ? "Running…" : "Run this Fal model"}
      </button>
    </div>
  );
}
