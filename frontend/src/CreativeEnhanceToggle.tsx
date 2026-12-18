type Props = {
  checked: boolean;
  onChange: (next: boolean) => void;
  hasFal: boolean | null;
};

/** Next to Enhance. Default OFF. Without a Fal key, say why Enhance cannot run. */
export default function CreativeEnhanceToggle({
  checked,
  onChange,
  hasFal,
}: Props) {
  if (hasFal === null) return null;
  if (!hasFal) {
    return (
      <p className="hint warn">
        Enhance needs a Fal key. Open Settings and paste one from fal.ai. It is billed on that key.
      </p>
    );
  }
  return (
    <div className="creative-enhance" data-testid="creative-enhance">
      <label className="param">
        <span>
          <input
            type="checkbox"
            checked={checked}
            onChange={(e) => onChange(e.target.checked)}
          />{" "}
          Creative Enhance
        </span>
      </label>
      <p className="hint">Creative = more detail. Off = tight rewrite for the model.</p>
    </div>
  );
}
