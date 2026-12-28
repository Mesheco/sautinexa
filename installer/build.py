"""Builds the Windows installer. It runs on Linux, and needs Python 3.13, npm and NSIS (makensis).

    python installer/build.py

The result is installer/out/SautiNexa-Setup-<version>.exe. It holds its own copy of Python and every
library, so the church computer needs neither Python nor Node.js. The speech models are not in it.
SautiNexa downloads them the first time it starts.
"""

import compileall
import hashlib
import py_compile
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from email.parser import Parser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "installer"
WORK, STAGE, OUT = HERE / "work", HERE / "work" / "stage", HERE / "out"
# The official Windows build from the Python Software Foundation, as published on nuget.org.
PYTHON = "3.13.17"
PYTHON_SHA256 = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"
# Parts of Python that SautiNexa never uses.
UNUSED = ("include", "libs", "Lib/ensurepip", "Lib/venv")
SCRIPTS = ("common.ps1", "allow-phones.ps1")
NPM_PARTS = ("react", "react-dom", "scheduler", "lucide-react")


def version() -> str:
    text = (ROOT / "backend/app/config.py").read_text(encoding="utf-8")
    return re.search(r'APP_VERSION = "([\d.]+)"', text)[1]


def run(*command: str | Path, folder: Path = ROOT) -> None:
    subprocess.run([str(part) for part in command], cwd=folder, check=True)


def add_python() -> None:
    package = WORK / f"python-{PYTHON}.nupkg"
    if not package.is_file():
        address = f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/python.{PYTHON}.nupkg"
        with urllib.request.urlopen(address, timeout=60) as source, package.open("wb") as file:
            shutil.copyfileobj(source, file)
    if hashlib.sha256(package.read_bytes()).hexdigest() != PYTHON_SHA256:
        package.unlink()
        raise SystemExit("The download of Python is not the expected file. Run this again.")
    with zipfile.ZipFile(package) as archive:
        archive.extractall(WORK / "nuget", [n for n in archive.namelist() if n.startswith("tools/")])
    target = STAGE / "python"
    shutil.move(WORK / "nuget" / "tools", target)
    for name in UNUSED:
        shutil.rmtree(target / name)
    # With this file, Python looks only here. Another Python on the computer cannot get in the way.
    major, minor = PYTHON.split(".")[:2]
    paths = ["DLLs", "Lib", r"Lib\site-packages", r"..\backend"]
    (target / f"python{major}{minor}._pth").write_text("\n".join(paths) + "\n")


def add_libraries() -> Path:
    packages = STAGE / "python/Lib/site-packages"
    shutil.rmtree(packages, ignore_errors=True)
    # Reading requirements.txt here would leave out what is needed only on Windows, such as tzdata,
    # so pip is asked as if it ran there.
    wheels = WORK / "wheels"
    shutil.rmtree(wheels, ignore_errors=True)
    windows = ["--platform", "win_amd64", "--python-version", ".".join(PYTHON.split(".")[:2])]
    windows += ["--only-binary=:all:"]
    pip = [sys.executable, "-m", "pip", "--disable-pip-version-check", "-q"]
    requirements = ROOT / "backend/requirements.txt"
    run(*pip, "download", *windows, "-d", wheels, "-r", requirements, "tzdata", "colorama",
        "msvc-runtime==14.51.36231")  # fmt: skip
    run(*pip, "install", *windows, "--no-deps", "--no-compile", "--target", packages,
        *sorted(wheels.glob("*.whl")))  # fmt: skip
    shutil.rmtree(packages / "bin", ignore_errors=True)
    # Microsoft's files must be beside python.exe, where Windows looks for them. The older ones that
    # came with Python are replaced, so that all are from the same version.
    for file in (packages / "Scripts").glob("*.dll"):
        if file.name.startswith(("msvcp140", "vcruntime140")):
            shutil.move(file, STAGE / "python" / file.name)
    shutil.rmtree(packages / "Scripts")
    for file in packages.glob("*.dll"):
        file.unlink()  # the same files again
    return packages


def add_program() -> None:
    kept = ["backend/app", "backend/migrations", "backend/alembic.ini", "README.md", "THIRD_PARTY_NOTICES.md", "docs"]
    kept += [f"scripts/{name}" for name in SCRIPTS]
    listed = subprocess.run(
        ["git", "ls-files", "-z", *kept], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout
    for name in filter(None, listed.split("\0")):  # only what is in Git, so never your own data
        target = STAGE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    # Tells app/config.py that records belong in another folder.
    (STAGE / "backend/installed.txt").write_text("SautiNexa was installed by its installer.\n")
    run("npm", "ci", "--no-audit", "--no-fund", folder=ROOT / "frontend")
    run("npm", "run", "build", folder=ROOT / "frontend")
    shutil.copytree(ROOT / "frontend/dist", STAGE / "frontend/dist")
    shutil.copyfile(HERE / "sautinexa.ico", STAGE / "sautinexa.ico")


def add_licences(packages: Path) -> None:
    """The licences ask that their text goes with every copy."""
    parts = ["Software that comes with SautiNexa. THIRD_PARTY_NOTICES.md also names the speech models."]
    parts += [f"Python {PYTHON}\n\n" + (STAGE / "python/LICENSE.txt").read_text(encoding="utf-8")]
    for info in sorted(packages.glob("*.dist-info")):
        about = Parser().parsestr((info / "METADATA").read_text(encoding="utf-8"))
        texts = [
            file.read_text(encoding="utf-8", errors="replace")
            for file in sorted(info.rglob("*"))
            if file.is_file() and re.match(r"(licen[sc]e|copying|notice)", file.name, re.I)
        ]
        named = about["License-Expression"] or about["License"] or "see its website"
        title = f"{about['Name']} {about['Version']}: {named.splitlines()[0]}"
        parts.append("\n\n".join([title, *texts]))
    for name in NPM_PARTS:
        folder = ROOT / "frontend/node_modules" / name
        parts.append(f"{name}\n\n" + (folder / "LICENSE").read_text(encoding="utf-8"))
    line = "\n\n" + "=" * 80 + "\n\n"
    (STAGE / "licences.txt").write_text(line.join(parts), encoding="utf-8")


def main() -> None:
    if sys.version_info[:2] != tuple(map(int, PYTHON.split(".")[:2])):
        raise SystemExit(f"Use Python {PYTHON}, so that the prepared files fit.")
    shutil.rmtree(STAGE, ignore_errors=True)
    shutil.rmtree(WORK / "nuget", ignore_errors=True)
    STAGE.mkdir(parents=True)
    OUT.mkdir(exist_ok=True)
    add_python()
    packages = add_libraries()
    add_program()
    add_licences(packages)
    # Prepared now, so that the first start is quicker. Some libraries carry examples in old Python.
    compileall.compile_dir(
        STAGE, quiet=2, workers=0, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH
    )
    result = OUT / f"SautiNexa-Setup-{version()}.exe"
    size = sum(file.stat().st_size for file in STAGE.rglob("*") if file.is_file()) // 1024
    run("makensis", "-V2", f"-DVERSION={version()}", f"-DSTAGE={STAGE}", f"-DOUT={result}",
        f"-DSIZE={size}", HERE / "sautinexa.nsi")  # fmt: skip
    digest = hashlib.sha256(result.read_bytes()).hexdigest()
    print(f"{result}\n{result.stat().st_size / 1e6:.0f} MB, SHA-256 {digest}")


if __name__ == "__main__":
    main()
