"""Resolve stable runtimes once per build and download their matching resources."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import time
import urllib.request
import zipfile


REPOSITORIES = {"maafw": "MaaXYZ/MaaFramework", "mxu": "MaaXYZ/MXU"}
ATTEMPTS = 5
RETRY_SECONDS = 5
SCHEMAS = (
    "pipeline.schema.json", "interface.schema.json",
    "interface_import.schema.json", "interface_config.schema.json",
)


def stable_version(value):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+", value):
        raise ValueError(f"Expected a stable release version: {value!r}")
    return value


def retry(operation, label):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return operation()
        except (OSError, ValueError, EOFError, http.client.HTTPException, zipfile.BadZipFile, tarfile.TarError):
            if attempt == ATTEMPTS:
                raise
            print(f"{label}: retry {attempt}/{ATTEMPTS - 1} in {RETRY_SECONDS}s", flush=True)
            time.sleep(RETRY_SECONDS)


def request(url):
    headers = {"User-Agent": "MaaPTCGP-runtime-builder"}
    # Never forward the CI token to release/CDN or raw-content hosts.
    if url.startswith("https://api.github.com/"):
        token = os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def get_json(url):
    def load():
        with urllib.request.urlopen(request(url), timeout=30) as response:
            return json.load(response)
    return retry(load, "Fetch release metadata")


def release(kind, version=None):
    suffix = f"tags/{stable_version(version)}" if version else "latest"
    data = get_json(f"https://api.github.com/repos/{REPOSITORIES[kind]}/releases/{suffix}")
    stable_version(data["tag_name"])
    if data.get("draft") or data.get("prerelease"):
        raise ValueError("A draft or prerelease cannot be used for a stable build")
    if version and data["tag_name"] != version:
        raise ValueError("Release version does not match the build selection")
    return data


def resolve():
    versions = {kind: release(kind)["tag_name"] for kind in REPOSITORIES}
    print(json.dumps(versions))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            for kind, version in versions.items():
                output.write(f"{kind}_version={version}\n")


def select_asset(data, kind, target_os, arch):
    prefix = "MAA" if kind == "maafw" else "MXU"
    stem = f"{prefix}-{target_os}-{arch}-{data['tag_name']}"
    names = {stem + extension for extension in (".zip", ".tar.gz")}
    matches = [asset for asset in data["assets"] if asset["name"] in names]
    if len(matches) != 1:
        raise ValueError(f"Expected one official asset for {stem}, found {len(matches)}")
    return matches[0]


def download_asset(asset, destination):
    def download():
        digest = hashlib.sha256()
        size = 0
        with urllib.request.urlopen(request(asset["browser_download_url"]), timeout=30) as response:
            with destination.open("wb") as output:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        if size != asset["size"]:
            raise ValueError("Downloaded asset size does not match GitHub metadata")
        expected = asset.get("digest")
        if expected and expected != "sha256:" + digest.hexdigest():
            raise ValueError("Downloaded asset SHA-256 does not match GitHub metadata")
        if destination.name.endswith(".zip"):
            with zipfile.ZipFile(destination) as archive:
                if archive.testzip() is not None:
                    raise ValueError("ZIP integrity check failed")
        print(f"Verified {asset['name']}: {size} bytes, sha256:{digest.hexdigest()}")
    retry(download, f"Download {asset['name']}")


def unpack(archive_path, target, directories=None, macos_app=False):
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        if archive_path.name.endswith(".zip"):
            with zipfile.ZipFile(archive_path) as archive:
                for name in archive.namelist():
                    if not (stage / name).resolve().is_relative_to(stage.resolve()):
                        raise ValueError("Archive contains an unsafe path")
                archive.extractall(stage)
        else:
            with tarfile.open(archive_path, "r:gz") as archive:
                archive.extractall(stage, filter="data")
        if directories:
            for name in directories:
                shutil.copytree(stage / name, target / name, dirs_exist_ok=True)
            # Windows release archives omit the optional debug symbols.
            if (stage / "symbols").is_dir():
                shutil.copytree(stage / "symbols", target / "symbols", dirs_exist_ok=True)
        elif macos_app and (stage / "mxu.app/Contents/MacOS").is_dir():
            # MXU 2.12 ships a signed app instead of a bare executable.
            # Our project builds its own app wrapper around the portable layout.
            shutil.copytree(stage / "mxu.app/Contents/MacOS", target, dirs_exist_ok=True)
            for item in stage.iterdir():
                if item.is_file():
                    shutil.copy2(item, target / item.name)
        else:
            shutil.copytree(stage, target, dirs_exist_ok=True)


def fetch_runtime(args):
    data = release(args.kind, args.version)
    asset = select_asset(data, args.kind, args.os, args.arch)
    args.cache.mkdir(parents=True, exist_ok=True)
    archive = args.cache / asset["name"]
    download_asset(asset, archive)
    # Keep checked-in schemas and project extensions untouched.
    directories = ("bin", "include", "share") if args.kind == "maafw" else None
    unpack(archive, args.output, directories, macos_app=args.kind == "mxu" and args.os == "macos")


def fetch_schema(args):
    stable_version(args.version)
    # Stage the whole set so failed downloads never leave a partial schema set.
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for name in SCHEMAS:
            url = f"https://raw.githubusercontent.com/MaaXYZ/MaaFramework/{args.version}/tools/{name}"
            data = get_json(url)
            if data.get("type") != "object" or "$schema" not in data:
                raise ValueError(f"Invalid official schema: {name}")
            (stage / name).write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
        # These files are project extension points, not upstream replacements.
        for name in ("custom.action.schema.json", "custom.recognition.schema.json"):
            shutil.copy2(args.extensions / name, stage / name)
        shutil.copytree(stage, args.output, dirs_exist_ok=True)
    print(f"Schema prepared for MaaFramework {args.version}")


def write_manifest(args):
    # Explicit allowlist: no host paths, environment, credentials or dev SHA.
    data = {
        "project_version": args.project_version,
        "maaframework_version": stable_version(args.maafw_version),
        "mxu_version": stable_version(args.mxu_version),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("resolve")
    runtime = commands.add_parser("runtime")
    runtime.add_argument("--kind", choices=REPOSITORIES, required=True)
    runtime.add_argument("--version", required=True)
    runtime.add_argument("--os", choices=("win", "linux", "macos"), required=True)
    runtime.add_argument("--arch", choices=("x86_64", "aarch64"), required=True)
    runtime.add_argument("--output", type=Path, required=True)
    runtime.add_argument("--cache", type=Path, default=Path("build/runtime-downloads"))
    schema = commands.add_parser("schema")
    schema.add_argument("--version", required=True)
    schema.add_argument("--extensions", type=Path, default=Path("deps/tools"))
    schema.add_argument("--output", type=Path, default=Path("build/runtime-schema"))
    manifest = commands.add_parser("manifest")
    manifest.add_argument("--project-version", required=True)
    manifest.add_argument("--maafw-version", required=True)
    manifest.add_argument("--mxu-version", required=True)
    manifest.add_argument("--output", type=Path, default=Path("install/runtime-versions.json"))
    args = parser.parse_args()
    if args.command == "resolve":
        resolve()
    elif args.command == "runtime":
        fetch_runtime(args)
    elif args.command == "schema":
        fetch_schema(args)
    else:
        write_manifest(args)


if __name__ == "__main__":
    main()
