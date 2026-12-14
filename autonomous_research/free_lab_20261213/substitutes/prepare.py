"""Fetch pinned public inputs locally; refuse changed bundles and prior runtime roots."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
import sys
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
ALT = Path(sys.prefix).name == ".v013"
RUNTIME = HERE / ("runtime013" if ALT else "runtime")
FILES = {
    "data-0.1.0.bundle": (
        "https://s3.us-west-2.amazonaws.com/appworld.dev/data-0.1.0.bundle",
        "fd9f9608c2ec71ed0ac25c3633a738b9129a318a129e31230425b9188e508250",
    ),
    "in_n_out.zip": (
        "https://drive.usercontent.google.com/download?id=1rCzkoOJgZ-iNTzvgQYWw4ehznM3daRGz&export=download&confirm=t",
        "90709814f3d711c173f1b774db3427bc1cfcba36d37fba6266284b91110e9d66",
    ),
}


def fetch(filename):
    path = CACHE / filename
    url, digest = FILES[filename]
    if path.is_file():
        raw = path.read_bytes()
    else:
        with urlopen(url, timeout=180) as response:
            raw = response.read(50_000_000)
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected digest for {filename}")
    if not path.exists():
        path.write_bytes(raw)


def main():
    CACHE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, FILES))
    RUNTIME.mkdir(exist_ok=True)
    os.chdir(RUNTIME)
    os.environ["APPWORLD_ROOT"] = str(RUNTIME)
    os.environ["APPWORLD_CACHE"] = str(CACHE / ("appworld013" if ALT else "appworld"))
    from appworld.install import install_package
    from appworld.download import unpack_bundle, PASSWORD, SALT
    import appworld
    site = Path(appworld.__file__).resolve()
    if not site.is_relative_to((HERE / (".v013" if ALT else ".venv")).resolve()):
        raise RuntimeError("Use the dedicated .venv")
    if not (site.parent / "apps/phone/apis.py").exists():
        install_package()
    if not (RUNTIME / "data").exists():
        unpack_bundle(bundle_file_path=str(CACHE / "data-0.1.0.bundle"),
                      base_directory=str(RUNTIME), password=PASSWORD, salt=SALT)
    print("Verified public bundles. AppWorld tasks:", len(list((RUNTIME / "data/tasks").glob("*"))))


if __name__ == "__main__":
    main()
