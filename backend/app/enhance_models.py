"""
Curated OpenRouter models for Enhance.

Prices are OpenRouter's published per-token rates, checked 10 Dec 2026
(https://openrouter.ai/api/v1/models). A typical Enhance call is about
1,500 input tokens and 500 output tokens. The dollar figure is that
assumption, not a quote.
"""

from __future__ import annotations

from dataclasses import dataclass

# ~1–2k tokens per call. Split used for the Settings cost line.
ASSUMED_INPUT_TOKENS = 1500
ASSUMED_OUTPUT_TOKENS = 500

# Provisional default: vision-capable, strong at short rewrites, and cheaper
# than Gemini Flash Lite or GPT-5 mini. Confirm with bench_enhance.py.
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
        amount = self.estimate_usd()
        if amount < 0.01:
            return f"about ${amount:.4f} per Enhance"
        return f"about ${amount:.3f} per Enhance"


ENHANCE_MODELS: tuple[EnhanceModel, ...] = (
    EnhanceModel(
        id="anthropic/claude-haiku-5.5",
        label="Claude Haiku 5.5",
        input_per_million=0.10,
        output_per_million=0.50,
        vision=True,
        recommended=True,
        notes="Recommended. Sees stills. Strong at short rewrites, and cheaper than Gemini Flash Lite.",
    ),
    EnhanceModel(
        id="qwen/qwen3.7-flash",
        label="Qwen 3.7 Flash",
        input_per_million=0.03,
        output_per_million=0.13,
        vision=True,
        notes="Cheapest in this list. Sees stills. Confirm quality with the benchmark script.",
    ),
    EnhanceModel(
        id="deepseek/deepseek-v4-flash",
        label="DeepSeek V4 Flash",
        input_per_million=0.09,
        output_per_million=0.18,
        vision=False,
        notes="Text only. A still attached to Enhance is described in words, not shown to the model.",
    ),
    EnhanceModel(
        id="google/gemini-3.1-flash-lite",
        label="Gemini 3.1 Flash Lite",
        input_per_million=0.25,
        output_per_million=1.50,
        vision=True,
        notes="Cheap Gemini Flash. Sees stills, video, and audio.",
    ),
    EnhanceModel(
        id="openai/gpt-5-mini",
        label="GPT-5 mini",
        input_per_million=0.25,
        output_per_million=2.00,
        vision=True,
        notes="OpenAI's small GPT-5. Sees stills.",
    ),
    EnhanceModel(
        id="google/gemini-3.8-flash",
        label="Gemini 3.8 Flash",
        input_per_million=0.825,
        output_per_million=4.125,
        vision=True,
        notes="Current full Gemini Flash. Sees stills. Costs more than Flash Lite.",
    ),
    EnhanceModel(
        id="x-ai/grok-4.3",
        label="Grok 4.3",
        input_per_million=1.25,
        output_per_million=2.50,
        vision=True,
        notes=(
            "Cheapest Grok on OpenRouter as of 10 Dec 2026. "
            "There is no separate Grok Fast id in the live catalog."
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
