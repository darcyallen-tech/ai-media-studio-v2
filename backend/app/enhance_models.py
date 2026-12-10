"""
Curated OpenRouter models for Enhance.

The Settings cost line is the range measured on Darcy's PC (10 Dec 2026):
about 300 input tokens and 100–600 output tokens per call. Published
per-token rates are still stored so the benchmark can price a real call.
"""

from __future__ import annotations

from dataclasses import dataclass

# Measured on the six-prompt bench, not the earlier 1,500/500 guess.
ASSUMED_INPUT_TOKENS = 300
ASSUMED_OUTPUT_TOKENS = 350

# Bench winner: rich rewrites, keeps edit prompts as edit instructions,
# about 1.1–2.2s and $0.00006–$0.00009.
RECOMMENDED_ENHANCE_MODEL = "anthropic/claude-haiku-5.5"


@dataclass(frozen=True)
class EnhanceModel:
    id: str
    label: str
    # USD per 1,000,000 tokens
    input_per_million: float
    output_per_million: float
    vision: bool
    notes: str
    # What Settings shows. From the bench, not a fresh formula.
    measured_cost: str
    recommended: bool = False

    def estimate_usd(
        self,
        *,
        input_tokens: int = ASSUMED_INPUT_TOKENS,
        output_tokens: int = ASSUMED_OUTPUT_TOKENS,
    ) -> float:
        return (
            input_tokens * self.input_per_million
            + output_tokens * self.output_per_million
        ) / 1_000_000

    def cost_label(self) -> str:
        return self.measured_cost


ENHANCE_MODELS: tuple[EnhanceModel, ...] = (
    EnhanceModel(
        id="anthropic/claude-haiku-5.5",
        label="Claude Haiku 5.5",
        input_per_million=0.10,
        output_per_million=0.50,
        vision=True,
        recommended=True,
        measured_cost="about $0.00006–$0.00009 per Enhance",
        notes=(
            "Recommended. Best of the bench: about 1–2 seconds, rich prompts, "
            "and it keeps an edit request as edit instructions. Sees stills."
        ),
    ),
    EnhanceModel(
        id="deepseek/deepseek-v4-flash",
        label="DeepSeek V4 Flash",
        input_per_million=0.09,
        output_per_million=0.18,
        vision=False,
        measured_cost="about $0.0001–$0.0002 per Enhance",
        notes=(
            "Light rewrites. Often leaves the prompt almost as written. "
            "Text only, and some calls spend 400–800 output tokens on reasoning."
        ),
    ),
    EnhanceModel(
        id="google/gemini-3.1-flash-lite",
        label="Gemini 3.1 Flash Lite",
        input_per_million=0.25,
        output_per_million=1.50,
        vision=True,
        measured_cost="about $0.0001 per Enhance",
        notes=(
            "Budget option. Fast, but it turned sky-swap and declutter prompts "
            "into full scene descriptions instead of edit instructions."
        ),
    ),
    EnhanceModel(
        id="google/gemini-3.8-flash",
        label="Gemini 3.8 Flash",
        input_per_million=0.825,
        output_per_million=4.125,
        vision=True,
        measured_cost="about $0.0013–$0.0024 per Enhance",
        notes="Premium. Good rewrites, about 5–7 seconds. Sees stills.",
    ),
    EnhanceModel(
        id="x-ai/grok-4.3",
        label="Grok 4.3",
        input_per_million=1.25,
        output_per_million=2.50,
        vision=True,
        measured_cost="about $0.0016 per Enhance",
        notes=(
            "Light rewrites. On the bench it often returned the prompt almost unchanged. "
            "About 4–18 seconds. Sees stills."
        ),
    ),
)


def model_by_id(model_id: str | None) -> EnhanceModel | None:
    raw = (model_id or "").strip()
    if not raw:
        return None
    for spec in ENHANCE_MODELS:
        if spec.id == raw:
            return spec
    return None


def recommended_model() -> EnhanceModel:
    for spec in ENHANCE_MODELS:
        if spec.recommended or spec.id == RECOMMENDED_ENHANCE_MODEL:
            return spec
    return ENHANCE_MODELS[0]


def estimate_for_id(
    model_id: str,
    *,
    input_tokens: int,
    output_tokens: int,
) -> float | None:
    spec = model_by_id(model_id)
    if spec is None:
        return None
    return spec.estimate_usd(input_tokens=input_tokens, output_tokens=output_tokens)


def active_enhance_model() -> tuple[str, str]:
    """Model id and a short label from Settings. Custom text wins."""
    from app.prefs import load_prefs

    prefs = load_prefs()
    custom = str(prefs.get("enhance_model_custom") or "").strip()
    if custom:
        return custom, custom
    chosen = model_by_id(str(prefs.get("enhance_model") or ""))
    spec = chosen or recommended_model()
    return spec.id, spec.label


def enhance_models_for_ui() -> list[dict]:
    active_id, _label = active_enhance_model()
    rows = []
    for spec in ENHANCE_MODELS:
        rows.append(
            {
                "id": spec.id,
                "label": spec.label + (" (Recommended)" if spec.recommended else ""),
                "recommended": spec.recommended,
                "vision": spec.vision,
                "notes": spec.notes,
                "cost": spec.cost_label(),
                "estimate_usd": round(spec.estimate_usd(), 6),
                "selected": spec.id == active_id,
            }
        )
    return rows
