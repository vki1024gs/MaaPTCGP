"""Offline checks for release selection, retry integrity and manifest privacy."""

import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import tarfile
import unittest
from unittest.mock import patch
import zipfile


spec = importlib.util.spec_from_file_location(
    "runtime_dependencies", Path(__file__).parents[1] / "ci/runtime_dependencies.py"
)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class RuntimeDependenciesTests(unittest.TestCase):
    def test_runtime_archive_without_optional_symbols(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "windows.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                for name in ("bin", "include", "share"):
                    archive.writestr(f"{name}/file", "runtime")
            target = root / "deps"
            runtime.unpack(archive_path, target, ("bin", "include", "share"))
            self.assertTrue((target / "bin/file").is_file())
            self.assertFalse((target / "symbols").exists())

    def test_macos_mxu_app_is_unwrapped_to_portable_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            binary = source / "mxu.app/Contents/MacOS/mxu"
            binary.parent.mkdir(parents=True)
            binary.write_text("executable")
            binary.chmod(0o755)
            (source / "LICENSE").write_text("license")
            archive_path = root / "mxu.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                for item in source.iterdir():
                    archive.add(item, arcname=item.name)
            target = root / "MXU"
            runtime.unpack(archive_path, target, macos_app=True)
            self.assertEqual((target / "mxu").read_text(), "executable")
            self.assertTrue(os.access(target / "mxu", os.X_OK))
            self.assertTrue((target / "LICENSE").is_file())
            self.assertFalse((target / "mxu.app").exists())

    def test_reject_prereleases_and_unexpected_release(self):
        for version in ("v6.0.0-beta.1", "latest", "../../main"):
            with self.assertRaises(ValueError):
                runtime.stable_version(version)
        with patch.object(runtime, "get_json", return_value={
            "tag_name": "v6.0.1", "prerelease": False, "draft": False,
        }):
            with self.assertRaises(ValueError):
                runtime.release("maafw", "v6.0.0")

    def test_asset_selection_requires_one_exact_platform_match(self):
        good = {"name": "MXU-macos-aarch64-v2.12.3.tar.gz"}
        data = {"tag_name": "v2.12.3", "assets": [good, {"name": "MXU-macos-x86_64-v2.12.3.tar.gz"}]}
        self.assertEqual(runtime.select_asset(data, "mxu", "macos", "aarch64"), good)
        data["assets"].append(good)
        with self.assertRaises(ValueError):
            runtime.select_asset(data, "mxu", "macos", "aarch64")

    def test_corrupt_download_retries_at_fixed_interval(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("bin/library", "valid runtime")
        payload = buffer.getvalue()
        asset = {
            "name": "runtime.zip", "browser_download_url": "https://github.com/example/runtime.zip",
            "size": len(payload), "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        }
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / asset["name"]
            with patch.object(runtime.urllib.request, "urlopen", side_effect=[
                io.BytesIO(b"truncated"), io.BytesIO(payload),
            ]), patch.object(runtime.time, "sleep") as sleep:
                runtime.download_asset(asset, target)
                sleep.assert_called_once_with(5)
                self.assertEqual(target.read_bytes(), payload)
            with patch.object(runtime.urllib.request, "urlopen", side_effect=lambda *a, **kw: io.BytesIO(b"bad")), patch.object(runtime.time, "sleep") as sleep:
                with self.assertRaises(ValueError):
                    runtime.download_asset(asset, target)
                self.assertEqual(sleep.call_count, 4)
                self.assertTrue(all(call.args == (5,) for call in sleep.call_args_list))

    def test_token_is_only_added_to_github_api(self):
        with patch.dict(os.environ, {"GH_TOKEN": "test-secret"}):
            self.assertIsNotNone(runtime.request("https://api.github.com/repos/MaaXYZ/MXU/releases/latest").get_header("Authorization"))
            self.assertIsNone(runtime.request("https://github.com/MaaXYZ/MXU/releases/download/file").get_header("Authorization"))
            self.assertIsNone(runtime.request("https://raw.githubusercontent.com/MaaXYZ/MaaFramework/tag/file").get_header("Authorization"))

    def test_schema_preserves_extensions_and_no_partial_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ext = root / "extensions"
            ext.mkdir()
            for name in ("custom.action.schema.json", "custom.recognition.schema.json"):
                (ext / name).write_text('{"project": true}')
            args = argparse.Namespace(version="v6.0.0", extensions=ext, output=root / "schema")
            with patch.object(runtime, "get_json", return_value={"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object"}):
                runtime.fetch_schema(args)
            self.assertEqual((args.output / "custom.action.schema.json").read_text(), '{"project": true}')
            original = (args.output / "pipeline.schema.json").read_bytes()
            with patch.object(runtime, "get_json", side_effect=[{"$schema": "new", "type": "object"}, ValueError("bad schema")]):
                with self.assertRaises(ValueError):
                    runtime.fetch_schema(args)
            self.assertEqual((args.output / "pipeline.schema.json").read_bytes(), original)

    def test_manifest_only_contains_public_version_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(project_version="v0.3.7", maafw_version="v6.0.0", mxu_version="v2.12.3", output=Path(directory) / "versions.json")
            with patch.dict(os.environ, {"GH_TOKEN": "secret", "GITHUB_SHA": "private-sha"}):
                runtime.write_manifest(args)
            self.assertEqual(json.loads(args.output.read_text()), {
                "project_version": "v0.3.7", "maaframework_version": "v6.0.0", "mxu_version": "v2.12.3",
            })


if __name__ == "__main__":
    unittest.main()
