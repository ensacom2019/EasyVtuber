"""Behavioral checks using disposable synthetic parts, not character artwork."""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage
from package_psd import package, sha256


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="easyvtuber-test-", dir=Path.cwd())
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / "package.json"
        self.output = self.root / "sample.psd"
        self.parts = []
        for i, name in enumerate(["face", "mouth_open", "mouth_close"]):
            image = Image.new("RGBA", (20, 24))
            image.putpixel((3+i, 7+i), (20+i, 60+i, 90+i, 255))
            image.save(self.root / f"{name}.png")
            self.parts.append(image)
        self.spec = {"canvas": [20, 24], "layers": [
            {"name": name, "file": f"{name}.png", "visible": name != "mouth_open"}
            for name in ["face", "mouth_open", "mouth_close"]]}
        self.save_spec()

    def save_spec(self):
        self.manifest.write_text(json.dumps(self.spec), encoding="utf-8")

    def test_roundtrip_preserves_pixels_positions_order_visibility(self):
        before = [sha256(self.root / item["file"]) for item in self.spec["layers"]]
        report = package(self.manifest, self.output)
        psd = PSDImage.open(self.output)
        self.assertEqual(psd.size, (20, 24))
        self.assertEqual([layer.name for layer in psd], [item["name"] for item in self.spec["layers"]])
        for layer, source, item in zip(psd, self.parts, self.spec["layers"]):
            self.assertEqual(layer.offset, (0, 0))
            self.assertEqual(layer.topil().convert("RGBA").tobytes(), source.tobytes())
            self.assertEqual(layer.visible, item["visible"])
        self.assertEqual(before, [sha256(self.root / item["file"]) for item in self.spec["layers"]])
        self.assertEqual(report["psd_sha256"], sha256(self.output))

    def test_refuses_overwrite(self):
        package(self.manifest, self.output)
        original = sha256(self.output)
        with self.assertRaises(FileExistsError):
            package(self.manifest, self.output)
        self.assertEqual(original, sha256(self.output))

    def test_invalid_inputs_leave_no_output(self):
        cases = [
            {"name": "unsupported", "file": "face.png"},
            {"name": "face", "file": "../outside.png"},
            {"name": "face", "file": "face.png", "visible": "false"},
            {"name": "face", "file": "empty.png"},
            {"name": "face", "file": "wrong-size.png"},
            {"name": "face", "file": "rgb.png"},
        ]
        Image.new("RGBA", (20, 24)).save(self.root / "empty.png")
        Image.new("RGBA", (3, 4), "red").save(self.root / "wrong-size.png")
        Image.new("RGB", (20, 24), "red").save(self.root / "rgb.png")
        for case in cases:
            with self.subTest(case=case):
                self.spec["layers"] = [case]
                self.save_spec()
                with self.assertRaises(ValueError):
                    package(self.manifest, self.output)
                self.assertFalse(self.output.exists())
        self.spec["layers"] = [{"name": "face", "file": "face.png"}] * 2
        self.save_spec()
        with self.assertRaises(ValueError):
            package(self.manifest, self.output)


if __name__ == "__main__":
    unittest.main()
