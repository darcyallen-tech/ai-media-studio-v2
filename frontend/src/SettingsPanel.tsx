import { useEffect, useState } from "react";
import type { EdgeStyle, GridSnap } from "./canvasPrefs";
import type { ThemeName } from "./theme";
import { statusError } from "./http";
import { toast } from "./toast";

type KeyRow = { set: boolean; mask: string };

type SettingsBody = {
  keys?: { fal?: KeyRow; xai?: KeyRow };
  dashboards?: Record<string, string>;
  paths?: {
    outputs?: string;
    data_root?: string;
    v1_root?: string | null;
    resolve_inbox?: string | null;
    resolve_inbox_note?: string | null;
    resolve_outbox?: string;
  };
  preferences?: {
    theme?: string;
    retention_days?: number;
    grid_snap?: string;
    edge_style?: string;
    v1_root?: string;
    resolve_inbox?: string;
    enhance_model?: string;
    enhance_model_custom?: string;
  };
};

type BalanceRow = {
  ok?: boolean;
  label?: string;
  detail?: string;
  billing_url?: string;
  amount?: number | null;
};

type SpendMonth = {
  month: string;
  total: number;
  count: number;
  by_provider?: { provider: string; total: number }[];
};

type SpendBody = {
  this_month?: {
    month: string;
    total: number;
    count: number;
    by_provider?: { provider: string; total: number; count: number }[];
  };
  months?: SpendMonth[];
};

const DONATE_URL =
  "https://www.paypal.com/donate/?business=B8KD4347C4F9L&no_recurring=0&currency_code=CAD";

type Props = {
  open: boolean;
  onClose: () => void;
  theme: ThemeName;
  onTheme: (theme: ThemeName) => void;
  gridSnap: GridSnap;
  onGridSnap: (snap: GridSnap) => void;
  edgeStyle: EdgeStyle;
  onEdgeStyle: (style: EdgeStyle) => void;
};

function money(n: number | undefined) {
  if (n == null) return "$0.00";
  return `$${n.toFixed(2)}`;
}

export default function SettingsPanel({
  open,
  onClose,
  theme,
  onTheme,
  gridSnap,
  onGridSnap,
  edgeStyle,
  onEdgeStyle,
}: Props) {
  const [settings, setSettings] = useState<SettingsBody | null>(null);
  const [falDraft, setFalDraft] = useState("");
  const [enhanceModels, setEnhanceModels] = useState<
    { id: string; label: string; cost: string; notes: string; recommended?: boolean }[]
  >([]);
  const [enhanceModel, setEnhanceModel] = useState("");
  const [enhanceCustom, setEnhanceCustom] = useState("");
  const [saving, setSaving] = useState(false);
  const [balances, setBalances] = useState<Record<string, BalanceRow>>({});
  const [balBusy, setBalBusy] = useState(false);
  const [spend, setSpend] = useState<SpendBody | null>(null);
  const [spendError, setSpendError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retention, setRetention] = useState(90);
  const [retentionNever, setRetentionNever] = useState(false);
  const [v1Root, setV1Root] = useState("");
  const [inboxDraft, setInboxDraft] = useState("");

  async function loadSettings() {
    const res = await fetch("/settings");
    if (!res.ok) throw new Error(statusError("Settings", res.status));
    const body = (await res.json()) as SettingsBody;
    setSettings(body);
    setEnhanceModel(body.preferences?.enhance_model || "");
    setEnhanceCustom(body.preferences?.enhance_model_custom || "");
    setV1Root(body.preferences?.v1_root || body.paths?.v1_root || "");
    setInboxDraft(
      body.preferences?.resolve_inbox || body.paths?.resolve_inbox || "",
    );
    const days = body.preferences?.retention_days;
    if (days == null) {
      setRetention(90);
      setRetentionNever(false);
    } else if (days <= 0) {
      setRetention(0);
      setRetentionNever(true);
    } else {
      setRetention(days);
      setRetentionNever(false);
    }
  }

  async function loadSpend() {
    const res = await fetch("/settings/spend?granularity=month");
    if (!res.ok) throw new Error(statusError("Spend", res.status));
    setSpend((await res.json()) as SpendBody);
    setSpendError(null);
  }

  async function loadBalances() {
    setBalBusy(true);
    try {
      const res = await fetch("/settings/balances");
      if (!res.ok) throw new Error(statusError("Balances", res.status));
      const body = (await res.json()) as {
        fal?: BalanceRow;
        xai?: BalanceRow;
      };
      setBalances({
        fal: body.fal ?? {},
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Balance refresh failed.";
      setError(msg);
      toast(msg, true);
    } finally {
      setBalBusy(false);
    }
  }

  useEffect(() => {
    if (!open) return;
    setError(null);
    void loadSettings().catch((err: unknown) => {
      setError(err instanceof Error ? err.message : "Could not load settings.");
    });
    void loadSpend().catch((err: unknown) => {
      setSpend(null);
      setSpendError(err instanceof Error ? err.message : "Spend didn't load.");
    });
    void loadBalances();
    void fetch("/enhance/models")
      .then((res) => (res.ok ? res.json() : null))
      .then(
        (body: {
          models?: { id: string; label: string; cost: string; notes: string; recommended?: boolean }[];
          active_id?: string;
          custom?: string;
        } | null) => {
          if (!body) return;
          setEnhanceModels(body.models ?? []);
          if (body.custom) setEnhanceCustom(body.custom);
          if (!body.custom && body.active_id) setEnhanceModel(body.active_id);
        },
      )
      .catch(() => undefined);
  }, [open]);

  async function saveKeys() {
    setSaving(true);
    setError(null);
    try {
      const res = await fetch("/settings/keys", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          fal_key: falDraft.trim() || null,
        }),
      });
      const body = (await res.json()) as SettingsBody & { detail?: string };
      if (!res.ok) throw new Error(body.detail || "Save failed.");
      setSettings(body);
      setFalDraft("");
      toast("Keys saved.");
      void loadBalances();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Save failed.";
      setError(msg);
      toast(msg, true);
    } finally {
      setSaving(false);
    }
  }

  async function openPath(which: string) {
    try {
      const res = await fetch("/settings/open", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ which }),
      });
      const body = (await res.json()) as { detail?: string };
      if (!res.ok) throw new Error(body.detail || "Could not open folder.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not open folder.", true);
    }
  }

  async function saveEnhance() {
    try {
      const res = await fetch("/settings/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          enhance_model: enhanceModel,
          enhance_model_custom: enhanceCustom.trim(),
        }),
      });
      const body = (await res.json()) as { ok?: boolean; detail?: string };
      if (!res.ok || body.ok === false) {
        throw new Error(body.detail || "Could not save the Enhance model.");
      }
      toast(enhanceCustom.trim() ? "Enhance will use that model id." : "Enhance model saved.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Save failed.", true);
    }
  }

  async function saveRetention() {
    try {
      const days = retentionNever ? 0 : Math.max(0, Number(retention) || 0);
      const res = await fetch("/settings/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ retention_days: days }),
      });
      const body = (await res.json()) as {
        ok?: boolean;
        detail?: string;
        preferences?: { retention_days?: number };
      };
      if (!res.ok || body.ok === false) {
        throw new Error(body.detail || "Could not save preferences.");
      }
      const saved = body.preferences?.retention_days ?? days;
      setRetention(saved);
      setRetentionNever(saved <= 0);
      toast(
        saved <= 0
          ? "Auto-delete off."
          : `Auto-delete unpinned Uploads/Generated after ${saved} days.`,
      );
    } catch (err) {
      toast(err instanceof Error ? err.message : "Save failed.", true);
    }
  }

  async function savePaths() {
    try {
      const res = await fetch("/settings/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          v1_root: v1Root.trim(),
          resolve_inbox: inboxDraft.trim(),
        }),
      });
      const body = (await res.json()) as {
        ok?: boolean;
        detail?: string;
        preferences?: { v1_root?: string; resolve_inbox?: string };
      };
      if (!res.ok || body.ok === false) {
        throw new Error(body.detail || "Could not save paths.");
      }
      setV1Root(body.preferences?.v1_root || "");
      setInboxDraft(body.preferences?.resolve_inbox || "");
      toast("Paths saved.");
      void loadSettings().catch(() => undefined);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Save failed.", true);
    }
  }

  function exportCsv() {
    const year = new Date().getFullYear();
    window.open(`/settings/spend/export.csv?year=${year}`, "_blank");
  }

  async function openDonate() {
    try {
      const res = await fetch("/settings/donate", { method: "POST" });
      if (res.ok) return;
    } catch {
      /* fall through to system/browser open */
    }
    window.open(DONATE_URL, "_blank", "noopener,noreferrer");
  }

  if (!open) return null;

  const keys = settings?.keys;
  const dash = settings?.dashboards ?? {};
  const paths = settings?.paths;
  const month = spend?.this_month;

  return (
    <aside className="settings">
      <form className="settings-form" onSubmit={(event) => event.preventDefault()}>
      <header className="library-head">
        <h2>Settings</h2>
        <button type="button" className="ghost" onClick={onClose}>
          Close
        </button>
      </header>

      {error ? (
        <p className="hint warn" role="alert">
          {error}
        </p>
      ) : null}

      <section className="settings-sec">
        <h3>API keys</h3>
        <p className="hint">
          Stored locally (not committed). Paste a new value to replace.
          Generation and Enhance both use this Fal key.
        </p>
        <KeyField
          label="fal"
          mask={keys?.fal?.mask}
          value={falDraft}
          onChange={setFalDraft}
          href={dash.fal}
        />
        <button
          type="button"
          className="ghost"
          disabled={saving}
          onClick={() => void saveKeys()}
        >
          {saving ? "Saving…" : "Save keys"}
        </button>
      </section>

      <section className="settings-sec">
        <h3>Preferences</h3>
        <p className="field-label">Theme</p>
        <div className="pills" role="tablist" aria-label="Theme">
          <button
            type="button"
            role="tab"
            aria-selected={theme === "day"}
            className={theme === "day" ? "pill mode on" : "pill mode"}
            onClick={() => onTheme("day")}
          >
            Day
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={theme === "night"}
            className={theme === "night" ? "pill mode on" : "pill mode"}
            onClick={() => onTheme("night")}
          >
            Night
          </button>
        </div>
        <p className="field-label">Grid snap</p>
        <p className="hint">Fine matches the canvas dots. Off is free placement.</p>
        <div className="pills" role="tablist" aria-label="Grid snap">
          {(
            [
              ["off", "Off"],
              ["fine", "Fine"],
              ["medium", "Medium"],
              ["coarse", "Coarse"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={gridSnap === id}
              className={gridSnap === id ? "pill modality on" : "pill modality"}
              onClick={() => onGridSnap(id)}
            >
              {label}
            </button>
          ))}
        </div>
        <p className="field-label">Connection style</p>
        <div className="pills" role="tablist" aria-label="Connection style">
          <button
            type="button"
            role="tab"
            aria-selected={edgeStyle === "curved"}
            className={edgeStyle === "curved" ? "pill modality on" : "pill modality"}
            onClick={() => onEdgeStyle("curved")}
          >
            Curved
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={edgeStyle === "straight"}
            className={
              edgeStyle === "straight" ? "pill modality on" : "pill modality"
            }
            onClick={() => onEdgeStyle("straight")}
          >
            Straight
          </button>
        </div>
        <label className="settings-field">
          <span>Auto-delete after (days)</span>
          <input
            className="model"
            type="number"
            min={0}
            step={1}
            disabled={retentionNever}
            value={retentionNever ? 0 : retention}
            onChange={(e) => setRetention(Math.max(0, Number(e.target.value) || 0))}
          />
        </label>
        <label className="param check">
          <input
            type="checkbox"
            checked={retentionNever}
            onChange={(e) => setRetentionNever(e.target.checked)}
          />
          Never
        </label>
        <button
          type="button"
          className="ghost"
          onClick={() => void saveRetention()}
        >
          Save retention
        </button>
      </section>

      <section className="settings-sec">
        <h3>Enhance model</h3>
        <p className="hint">
          Enhance rewrites your prompt through Fal OpenRouter and bills your Fal key.
          Cost assumes about 1,500 tokens in and 500 out.
        </p>
        <label className="field-label" htmlFor="enhance-model">
          Model
        </label>
        <select
          id="enhance-model"
          className="model"
          value={
            enhanceCustom.trim()
              ? ""
              : enhanceModel ||
                enhanceModels.find((row) => row.recommended)?.id ||
                enhanceModels[0]?.id ||
                ""
          }
          onChange={(e) => {
            setEnhanceModel(e.target.value);
            setEnhanceCustom("");
          }}
        >
          {enhanceModels.map((row) => (
            <option key={row.id} value={row.id}>
              {row.label} — {row.cost}
            </option>
          ))}
        </select>
        {!enhanceCustom.trim() &&
        enhanceModels.find(
          (row) =>
            row.id ===
            (enhanceModel ||
              enhanceModels.find((item) => item.recommended)?.id ||
              ""),
        )?.notes ? (
          <p className="hint">
            {
              enhanceModels.find(
                (row) =>
                  row.id ===
                  (enhanceModel ||
                    enhanceModels.find((item) => item.recommended)?.id ||
                    ""),
              )?.notes
            }
          </p>
        ) : null}
        <label className="field-label" htmlFor="enhance-custom">
          Other OpenRouter model id
        </label>
        <input
          id="enhance-custom"
          className="model"
          value={enhanceCustom}
          placeholder="vendor/model-id"
          onChange={(e) => setEnhanceCustom(e.target.value)}
        />
        <p className="hint">
          If this box has text, Enhance uses that id instead of the list.
        </p>
        <button type="button" className="ghost" onClick={() => void saveEnhance()}>
          Save Enhance model
        </button>
      </section>

      <section className="settings-sec">
        <h3>Balances</h3>
        <BalanceLine name="fal" row={balances.fal} />
        <button
          type="button"
          className="ghost"
          disabled={balBusy}
          onClick={() => void loadBalances()}
        >
          {balBusy ? "Refreshing…" : "Refresh"}
        </button>
      </section>

      <section className="settings-sec">
        <h3>Spend</h3>
        {spendError ? (
          <p className="hint warn" role="alert">
            {spendError}
          </p>
        ) : spend ? (
          <p className="hint">
            This month {month?.month ?? "—"}:{" "}
            <strong>{money(month?.total)}</strong> · {month?.count ?? 0} job(s)
          </p>
        ) : (
          <p className="hint">Loading spend…</p>
        )}
        <ul className="settings-list">
          {(month?.by_provider ?? []).map((p) => (
            <li key={p.provider}>
              {p.provider}: {money(p.total)} ({p.count})
            </li>
          ))}
        </ul>
        <table className="settings-table">
          <thead>
            <tr>
              <th>Month</th>
              <th>Total</th>
              <th>Jobs</th>
            </tr>
          </thead>
          <tbody>
            {(spend?.months ?? []).slice(0, 12).map((m) => (
              <tr key={m.month}>
                <td>{m.month}</td>
                <td>{money(m.total)}</td>
                <td>{m.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button type="button" className="ghost" onClick={exportCsv}>
          Annual CSV
        </button>
      </section>

      <section className="settings-sec">
        <h3>Paths</h3>
        <PathRow
          label="Outputs"
          value={paths?.outputs}
          onOpen={() => void openPath("outputs")}
        />
        <label className="settings-field">
          <span>V1 root (optional)</span>
          <input
            className="model"
            type="text"
            placeholder="Blank = disabled"
            value={v1Root}
            onChange={(e) => setV1Root(e.target.value)}
          />
        </label>
        <label className="settings-field">
          <span>Resolve inbox (optional)</span>
          <input
            className="model"
            type="text"
            placeholder="Blank = disabled"
            value={inboxDraft}
            onChange={(e) => setInboxDraft(e.target.value)}
          />
        </label>
        <button type="button" className="ghost" onClick={() => void savePaths()}>
          Save paths
        </button>
        <PathRow
          label="Resolve inbox (active)"
          value={paths?.resolve_inbox || paths?.resolve_inbox_note || "—"}
          onOpen={
            paths?.resolve_inbox
              ? () => void openPath("resolve_inbox")
              : undefined
          }
        />
        <PathRow
          label="Resolve outbox"
          value={paths?.resolve_outbox}
          onOpen={() => void openPath("resolve_outbox")}
        />
      </section>

      <section className="settings-sec">
        <h3>Support</h3>
        <p className="hint">
          AI Media Studio is free. API usage is billed by fal / xAI on
          your accounts. Donations are optional and support the developer.
        </p>
        <button type="button" className="ghost" onClick={() => void openDonate()}>
          Donate (optional)
        </button>
      </section>
      </form>
    </aside>
  );
}

function KeyField({
  label,
  mask,
  value,
  onChange,
  href,
}: {
  label: string;
  mask?: string;
  value: string;
  onChange: (v: string) => void;
  href?: string;
}) {
  return (
    <label className="settings-field">
      <span>
        {label}
        {href ? (
          <>
            {" "}
            <a href={href} target="_blank" rel="noreferrer">
              dashboard
            </a>
          </>
        ) : null}
      </span>
      <input
        className="model"
        type="password"
        autoComplete="off"
        placeholder={mask || "(not set)"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}

function BalanceLine({ name, row }: { name: string; row?: BalanceRow }) {
  return (
    <p className={row?.ok === false ? "hint warn" : "hint"} title={row?.detail}>
      {row?.label || `${name} · —`}
      {row?.billing_url ? (
        <>
          {" "}
          <a href={row.billing_url} target="_blank" rel="noreferrer">
            billing
          </a>
        </>
      ) : null}
    </p>
  );
}

function PathRow({
  label,
  value,
  onOpen,
}: {
  label: string;
  value?: string | null;
  onOpen?: () => void;
}) {
  return (
    <div className="settings-path">
      <p className="hint" title={value || ""}>
        <strong>{label}</strong>
        <br />
        {value || "—"}
      </p>
      {onOpen ? (
        <button type="button" className="ghost" onClick={onOpen}>
          Open folder
        </button>
      ) : null}
    </div>
  );
}
