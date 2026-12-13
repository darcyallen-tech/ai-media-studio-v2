"""Nano Banana 3 SVG, layer, and dense-perception outputs. No live Fal calls."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image  # noqa: E402

from app.fal.models import IMAGE_EDIT_MODELS, build_edit_arguments  # noqa: E402
from app.fal.outputs import (  # noqa: E402
    plan_output_files,
    preview_png_beside_svg,
    save_planned_files,
)
from app.fal_catalog import run_model  # noqa: E402
from app.library import kind_for  # noqa: E402
from app.vision_registry import (  # noqa: E402
    T2I_MODELS,
    build_vision_arguments,
    estimate_vision_cost,
)


def _png(folder: Path, name: str, size: tuple[int, int]) -> Path:
    path = folder / name
    Image.new("RGB", size, (20, 40, 60)).save(path)
    return path


def _write(_url: str, dest: Path, *_args, **_kwargs) -> None:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b"fake-bytes")


SVG_RESULT = {
    "svg": {
        "url": "https://example.test/files/layered",
        "content_type": "image/svg+xml",
        "file_name": "layered.svg",
    },
    "preview_image": {
        "url": "https://example.test/files/preview",
        "content_type": "image/png",
        "file_name": "preview.png",
    },
    "description": "A jazz poster.",
}

LAYER_RESULT = {
    "layers": [
        {
            "url": "https://example.test/files/layer0",
            "content_type": "image/png",
            "file_name": "bg.png",
        },
        {
            "url": "https://example.test/files/layer1",
            "content_type": "image/png",
            "file_name": "sofa.png",
        },
        {
            "url": "https://example.test/files/layer2",
            "content_type": "image/png",
            "file_name": "lamp.png",
        },
    ],
    "description": "Room split into three layers.",
}

def _perception(task: str) -> dict:
    return {
        "image": {
            "url": f"https://example.test/files/{task}",
            "content_type": "image/png",
            "file_name": f"{task}.png",
        },
        "task": task,
        "description": task,
    }


class OutputShapeTests(unittest.TestCase):
    def test_svg_saves_preview_then_matching_svg(self):
        planned = plan_output_files(SVG_RESULT)
        self.assertIsNotNone(planned)
        assert planned is not None
        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            saved, errors = save_planned_files(planned, folder, "poster", _write)
            self.assertEqual(errors, [])
            names = [Path(path).name for path in saved]
            self.assertEqual(names, ["poster.png", "poster.svg"])
            self.assertEqual(Path(saved[0]).read_bytes(), b"fake-bytes")
            self.assertEqual(Path(saved[1]).read_bytes(), b"fake-bytes")
            self.assertEqual(preview_png_beside_svg(saved[1]), Path(saved[0]))

    def test_layers_save_background_then_each_foreground(self):
        planned = plan_output_files(LAYER_RESULT)
        self.assertIsNotNone(planned)
        assert planned is not None
        with tempfile.TemporaryDirectory() as raw:
            saved, errors = save_planned_files(planned, Path(raw), "room", _write)
        self.assertEqual(errors, [])
        names = [Path(path).name for path in saved]
        self.assertEqual(
            names,
            ["room_L0_background.png", "room_L1.png", "room_L2.png"],
        )

    def test_each_perception_task_saves_its_png(self):
        for task in ("metric_depth", "surface_normals", "instance_segmentation"):
            planned = plan_output_files(_perception(task))
            self.assertIsNotNone(planned, task)
            assert planned is not None
            with tempfile.TemporaryDirectory() as raw:
                saved, errors = save_planned_files(planned, Path(raw), "room", _write)
            self.assertEqual(errors, [])
            self.assertEqual(Path(saved[0]).name, f"room_{task}.png")

    def test_plain_image_results_stay_on_the_normal_path(self):
        self.assertIsNone(
            plan_output_files({"images": [{"url": "https://example.test/a.png"}]})
        )
        self.assertIsNone(
            plan_output_files({"image": {"url": "https://example.test/a.png"}})
        )

    def test_library_keeps_svg(self):
        self.assertEqual(kind_for(Path("poster.svg")), "svg")
        self.assertEqual(kind_for(Path("poster.png")), "image")


class ArgumentTests(unittest.TestCase):
    def test_svg_card_sends_reference_stills(self):
        args = build_vision_arguments(
            T2I_MODELS["nano banana 3 svg"],
            prompt="A jazz poster",
            aspect_ratio="1:1",
            resolution="1K",
            ref_urls=[
                "https://example.test/ref-a.png",
                "https://example.test/ref-b.png",
            ],
        )
        self.assertEqual(
            args["image_urls"],
            ["https://example.test/ref-a.png", "https://example.test/ref-b.png"],
        )
        self.assertEqual(args["thinking_level"], "medium")
        self.assertNotIn("num_images", args)

    def test_layers_match_source_shape_and_accept_notes(self):
        spec = IMAGE_EDIT_MODELS["nano banana 3 layers"]
        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            source = _png(folder, "room.png", (1920, 1080))
            args, notes = build_edit_arguments(
                spec,
                prompt="separate the furniture",
                image_urls=["https://example.test/room.png"],
                parameters={"aspect_ratio": "auto", "num_layers": 5, "thinking_level": "high"},
                source_image_path=source,
            )
        self.assertEqual(args["aspect_ratio"], "16:9")
        self.assertEqual(args["num_layers"], 5)
        self.assertEqual(args["thinking_level"], "high")
        self.assertNotIn("layers", args)
        self.assertTrue(any("source still" in note for note in notes))

        described, _notes = build_edit_arguments(
            spec,
            prompt="",
            image_urls=["https://example.test/room.png"],
            parameters={
                "aspect_ratio": "4:3",
                "num_layers": 4,
                "layers": ["clean wall", "sofa", "lamp"],
            },
            source_image_path=None,
        )
        self.assertEqual(described["aspect_ratio"], "4:3")
        self.assertEqual(described["layers"], ["clean wall", "sofa", "lamp"])
        self.assertNotIn("num_layers", described)
        self.assertEqual(described["thinking_level"], "high")

        clamped, _notes = build_edit_arguments(
            spec,
            prompt="",
            image_urls=["https://example.test/room.png"],
            parameters={"num_layers": 9, "layers": ["only one line"]},
        )
        self.assertEqual(clamped["num_layers"], 6)
        self.assertNotIn("layers", clamped)

    def test_perception_task_picker(self):
        spec = IMAGE_EDIT_MODELS["nano banana 3 perception"]
        depth, _notes = build_edit_arguments(
            spec,
            prompt="",
            image_urls=["https://example.test/room.png"],
            parameters={},
        )
        self.assertEqual(depth["task"], "metric_depth")
        self.assertEqual(depth["thinking_level"], "high")
        self.assertEqual(depth["image_url"], "https://example.test/room.png")

        normals, _notes = build_edit_arguments(
            spec,
            prompt="ignore creases",
            image_urls=["https://example.test/room.png"],
            parameters={"task": "surface_normals"},
        )
        self.assertEqual(normals["task"], "surface_normals")

        masks, _notes = build_edit_arguments(
            spec,
            prompt="",
            image_urls=["https://example.test/room.png"],
            parameters={"task": "instance_segmentation", "target": "chair"},
        )
        self.assertEqual(masks["task"], "instance_segmentation")
        self.assertEqual(masks["target"], "chair")

        unknown, _notes = build_edit_arguments(
            spec,
            prompt="",
            image_urls=["https://example.test/room.png"],
            parameters={"task": "not-a-task"},
        )
        self.assertEqual(unknown["task"], "metric_depth")


class CostTests(unittest.TestCase):
    def test_estimates_follow_resolution(self):
        svg = T2I_MODELS["nano banana 3 svg"]
        one_k = estimate_vision_cost(svg, resolution="1K", aspect_ratio="1:1")
        four_k = estimate_vision_cost(svg, resolution="4K", aspect_ratio="1:1")
        eight_k = estimate_vision_cost(svg, resolution="8K", aspect_ratio="1:1")
        self.assertAlmostEqual(one_k, 0.08, places=2)
        self.assertGreater(four_k, one_k)
        self.assertGreater(eight_k, four_k)

        layers = IMAGE_EDIT_MODELS["nano banana 3 layers"]
        perception = IMAGE_EDIT_MODELS["nano banana 3 perception"]
        self.assertAlmostEqual(layers.estimate_cost(1, "1K"), 0.10, places=2)
        self.assertGreater(layers.estimate_cost(1, "4K"), layers.estimate_cost(1, "1K"))
        self.assertAlmostEqual(perception.estimate_cost(1, "1K"), 0.08, places=2)
        self.assertGreater(
            perception.estimate_cost(1, "8K"),
            perception.estimate_cost(1, "2K"),
        )


class BrowserAndCuratedSaveTests(unittest.TestCase):
    def _schema(self, *names: str) -> dict:
        return {
            "name": "Nano Banana 3",
            "fields": [
                {"name": name, "kind": "text", "required": name in ("prompt", "image_url", "task")}
                for name in names
            ],
        }

    def test_all_fal_models_saves_svg_layers_and_perception(self):
        expectations = [
            (
                "google/nano-banana-3/svg-layering",
                {"prompt": "A jazz poster"},
                ("prompt",),
                SVG_RESULT,
                (".png", ".svg"),
            ),
            (
                "google/nano-banana-3/layer-decomposition",
                {"image_url": "https://example.test/room.png"},
                ("image_url",),
                LAYER_RESULT,
                ("_L0_background.png", "_L1.png", "_L2.png"),
            ),
            (
                "google/nano-banana-3/dense-perception",
                {"image_url": "https://example.test/room.png", "task": "surface_normals"},
                ("image_url", "task"),
                _perception("surface_normals"),
                ("_surface_normals.png",),
            ),
        ]
        for endpoint, arguments, fields, payload, suffixes in expectations:
            with self.subTest(endpoint=endpoint):
                with tempfile.TemporaryDirectory() as raw:
                    with (
                        patch("app.fal_catalog.load_model_schema", return_value=self._schema(*fields)),
                        patch("app.fal_catalog.subscribe", return_value=payload),
                        patch("app.fal_catalog.download_url", side_effect=_write),
                    ):
                        result = run_model(endpoint, arguments, output_dir=raw)
                names = [Path(path).name for path in result["paths"]]
                self.assertEqual(len(names), len(suffixes))
                for name, suffix in zip(names, suffixes):
                    self.assertTrue(name.endswith(suffix), name)
                if endpoint.endswith("svg-layering"):
                    self.assertEqual(Path(names[0]).stem, Path(names[1]).stem)

    def test_curated_edit_saves_every_layer_and_perception_map(self):
        from app.fal.image_edit import run_image_edit

        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            source = _png(folder, "room.png", (1600, 900))
            with (
                patch("app.fal.image_edit.upload_file", return_value="https://example.test/room.png"),
                patch("app.fal.image_edit.subscribe", return_value=LAYER_RESULT),
                patch("app.fal.image_edit.download_url", side_effect=_write),
            ):
                layers = run_image_edit(
                    prompt="split the room",
                    image_paths=[str(source)],
                    model_choice="nano banana 3 layers",
                    parameters={"aspect_ratio": "auto", "num_layers": 3},
                    output_dir=folder,
                )
            self.assertTrue(layers.ok, layers.status)
            names = [Path(path).name for path in layers.paths]
            self.assertEqual(len(names), 3)
            self.assertTrue(names[0].endswith("_L0_background.png"))
            self.assertTrue(names[1].endswith("_L1.png"))
            self.assertTrue(names[2].endswith("_L2.png"))

            with (
                patch("app.fal.image_edit.upload_file", return_value="https://example.test/room.png"),
                patch("app.fal.image_edit.subscribe", return_value=_perception("metric_depth")),
                patch("app.fal.image_edit.download_url", side_effect=_write),
            ):
                depth = run_image_edit(
                    prompt="",
                    image_paths=[str(source)],
                    model_choice="nano banana 3 perception",
                    parameters={"task": "metric_depth"},
                    output_dir=folder,
                )
            self.assertTrue(depth.ok, depth.status)
            self.assertTrue(Path(depth.paths[0]).name.endswith("_metric_depth.png"))

    def test_curated_svg_saves_preview_and_svg(self):
        from app.vision_service import run_vision

        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            ref = _png(folder, "ref.png", (800, 800))
            sent: dict = {}

            def _subscribe(endpoint, arguments, on_progress=None):
                sent["endpoint"] = endpoint
                sent["arguments"] = arguments
                return SVG_RESULT

            with (
                patch("app.vision_service.upload_file", return_value="https://example.test/ref.png"),
                patch("app.vision_service.subscribe", side_effect=_subscribe),
                patch("app.vision_service.download_url", side_effect=_write),
            ):
                result = run_vision(
                    mode="text_to_image",
                    prompt="A jazz poster with a saxophone",
                    model_label="nano banana 3 svg",
                    ref_paths=[str(ref)],
                    aspect_ratio="1:1",
                    resolution="1K",
                    extra={"thinking_level": "high"},
                    output_dir=folder,
                )
        self.assertTrue(result.ok, result.status)
        self.assertEqual(sent["endpoint"], "google/nano-banana-3/svg-layering")
        self.assertEqual(sent["arguments"]["thinking_level"], "high")
        self.assertEqual(sent["arguments"]["image_urls"], ["https://example.test/ref.png"])
        names = [Path(path).name for path in result.paths]
        self.assertEqual(len(names), 2)
        self.assertTrue(names[0].endswith(".png"))
        self.assertTrue(names[1].endswith(".svg"))
        self.assertEqual(Path(names[0]).stem, Path(names[1]).stem)


if __name__ == "__main__":
    unittest.main()
