"""
Benchmark Enhance models on your machine.

Uses the Fal key saved in the app (Settings) first, then FAL_KEY from
the repo .env or the environment. Does not print the key.
Runs the same prompts through each curated Enhance model and writes a markdown
report with latency, token use, estimated cost, and the rewritten prompts.

    python backend/scripts/bench_enhance.py
    python backend/scripts/bench_enhance.py --out docs/enhance_bench.md

This spends Fal credit. A full run is 6 prompts times the curated list.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402

# .env fills the environment so it is the fallback. Settings still wins.
load_dotenv(ROOT / ".env")

from app.secrets_store import effective_fal_key  # noqa: E402

_settings_key = effective_fal_key()
if _settings_key:
    os.environ["FAL_KEY"] = _settings_key

from app.enhance_models import (  # noqa: E402
    ENHANCE_MODELS,
    estimate_for_id,
)
from app.openrouter_client import (  # noqa: E402
    EnhanceConfigError,
    complete_chat,
)

SYSTEM = (
    "You rewrite image, video, music, and voice prompts for a media studio. "
    "Keep the user's intent. Do not add lectures. "
    'Return JSON only: {"prompt": "<rewritten prompt>"}.'
)

PROMPTS: list[tuple[str, str]] = [
    (
        "Image · listing kitchen",
        "Mode: image\nModality: t2i\nModel: FLUX 3.1\n\n"
        "User prompt:\n"
        "bright modern kitchen, white cabinets, a bit messy, for a house listing",
    ),
    (
        "Video · dusk exterior reel",
        "Mode: video\nModality: t2v\nModel: Kling 4.0\n\n"
        "User prompt:\n"
        "slow push in on a suburban house at blue hour, warm windows, vertical reel",
    ),
    (
        "Music · listing bed",
        "Mode: audio\nModality: music\nModel: ElevenLabs Music\n"
        "Instrumental: true\n\n"
        "User prompt:\n"
        "soft acoustic guitar and light piano, hopeful, 30 seconds, no vocals, real estate video",
    ),
    (
        "Still · hero exterior",
        "Mode: image\nModality: i2i\nModel: FLUX 3.1 Edit\n\n"
        "User prompt:\n"
        "replace the grey sky with a clear late-afternoon sky, keep the house and lawn exactly",
    ),
    (
        "Still · declutter",
        "Mode: image\nModality: i2i\nModel: Nano Banana 3\n\n"
        "User prompt:\n"
        "remove the shoes, bags, and kids toys from the living room floor, do not change the furniture",
    ),
    (
        "Voice · listing read",
        "Mode: audio\nModality: voiceover\nModel: Eleven v4\n\n"
        "User prompt:\n"
        "Welcome to this bright three bedroom home, with a renovated kitchen and a quiet backyard.",
    ),
]


def _clip(text: str, limit: int = 700) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Enhance models on Fal OpenRouter.")
    parser.add_argument(
        "--out",
        default=str(ROOT / "docs" / "enhance_bench.md"),
        help="Markdown report path",
    )
    args = parser.parse_args()
    if not effective_fal_key():
        print(
            "No Fal key. Save one in the app Settings, or set FAL_KEY in the repo .env.",
            file=sys.stderr,
        )
        return 1
    out_path = Path(args.out)
    lines: list[str] = [
        "# Enhance model benchmark",
        "",
        "Same six prompts through each curated model on Fal OpenRouter.",
        "Cost uses that model's published per-token price when we have one.",
        "Latency is the wall clock of the HTTP call on this PC.",
        "",
    ]
    for spec in ENHANCE_MODELS:
        print(f"\n== {spec.label} ({spec.id})", flush=True)
        lines.append(f"## {spec.label}")
        lines.append("")
        lines.append(f"`{spec.id}`" + (" · Recommended" if spec.recommended else ""))
        lines.append("")
        lines.append("| Prompt | Latency | Tokens in | Tokens out | Est. cost | Output |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for title, user in PROMPTS:
            print(f"  {title} …", flush=True)
            started = time.perf_counter()
            try:
                result = complete_chat(
                    model=spec.id,
                    messages=[
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": user},
                    ],
                    temperature=0.4,
                    max_tokens=800,
                )
            except EnhanceConfigError as exc:
                print(exc, file=sys.stderr)
                return 1
            except Exception as exc:
                elapsed = time.perf_counter() - started
                lines.append(
                    f"| {title} | {elapsed:.1f}s | — | — | — | FAILED: {_clip(str(exc), 180)} |"
                )
                print(f"    failed: {exc}", flush=True)
                continue
            cost = estimate_for_id(
                spec.id,
                input_tokens=result.prompt_tokens or 0,
                output_tokens=result.completion_tokens or 0,
            )
            cost_cell = f"${cost:.5f}" if cost is not None else "—"
            lines.append(
                "| {title} | {sec:.1f}s | {pin} | {pout} | {cost} | {text} |".format(
                    title=title,
                    sec=result.elapsed_s,
                    pin=result.prompt_tokens if result.prompt_tokens is not None else "—",
                    pout=result.completion_tokens if result.completion_tokens is not None else "—",
                    cost=cost_cell,
                    text=_clip(result.text).replace("|", "/"),
                )
            )
            print(
                f"    {result.elapsed_s:.1f}s  in={result.prompt_tokens} out={result.completion_tokens}",
                flush=True,
            )
        lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
