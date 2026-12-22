"""The speech models: which ones we use, where they live, and how to install them.

Install or check them with: python -m app.speech.models
"""

import hashlib
import shutil
import sys
import tarfile
import time
import urllib.error
import urllib.request
from array import array
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings

DOWNLOADS = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models"
WHISPER = "sherpa-onnx-whisper"
OMNILINGUAL = "sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12"


@dataclass(frozen=True)
class SpeechModel:
    name: str
    description: str
    archive: str  # the file to download
    sha256: str  # proves that the download is complete and unchanged
    size: int  # bytes
    files: tuple[str, ...]  # what we keep from the archive

    def folder(self, models_dir: Path) -> Path:
        return models_dir / self.name

    def installed(self, models_dir: Path) -> bool:
        return all((self.folder(models_dir) / name).is_file() for name in self.files)


def whisper(size: str, sha256: str, archive_size: int) -> SpeechModel:
    return SpeechModel(
        name=f"whisper-{size}",
        description=f"English speech (Whisper {size})",
        archive=f"{WHISPER}-{size}.tar.bz2",
        sha256=sha256,
        size=archive_size,
        files=(
            f"{size}-encoder.int8.onnx",
            f"{size}-decoder.int8.onnx",
            f"{size}-tokens.txt",
            "test_wavs/0.wav",
        ),
    )


VOICE_DETECTOR = SpeechModel(
    name="silero-vad",
    description="Voice detector (Silero)",
    archive="silero_vad.onnx",
    sha256="9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6",
    size=643_854,
    files=("silero_vad.onnx",),
)
ENGLISH_MODELS = {
    "base": whisper(
        "base", "911b2083efd7c0dca2ac3b358b75222660dc09fb716d64fbfc417ba6c99ff3de", 207_557_382
    ),
    "small": whisper(
        "small", "486a46afbb7ba798507190ffe02fea2dd726049af212e774537efac6afb210a6", 639_387_718
    ),
}
KISWAHILI_MODEL = SpeechModel(
    name="omnilingual-300m",
    description="Kiswahili speech (Omnilingual 300M)",
    archive=f"{OMNILINGUAL}.tar.bz2",
    sha256="cdcd0559c7c73efed54209a926e321afc914d046c5fdbf3665f00dc78180e5ed",
    size=292_571_207,
    files=("model.int8.onnx", "tokens.txt", "LICENSE"),
)


# Where the Kiswahili model keeps one starting score for each of its 9,812 letters.
# The position is safe to rely on, because the download must match the sha256 above.
LETTER_SCORES_AT = 18_926_565


def use_latin_letters_only(folder: Path) -> None:
    """Stops the Kiswahili model from writing some words in Arabic or other letters.

    The model knows the alphabets of 1,600 languages. This gives every letter outside a-z, 0-9
    and simple punctuation a score so low that the model always picks its best Latin letter.
    """
    lines = (folder / "tokens.txt").read_text(encoding="utf-8").splitlines()
    letters = [line.rsplit(" ", 1)[0] for line in lines]
    with (folder / "model.int8.onnx").open("r+b") as file:
        file.seek(LETTER_SCORES_AT)
        scores = array("f", file.read(4 * len(letters)))
        for number, letter in enumerate(letters):
            if not letter.isascii():
                scores[number] = -1000.0
        file.seek(LETTER_SCORES_AT)
        file.write(scores.tobytes())


class DownloadError(Exception):
    """A download problem, explained for the person running setup."""


def fetch(url: str, target: Path, expected_size: int) -> None:
    """Download a file. If an earlier try was cut off, continue from where it stopped."""
    have = target.stat().st_size if target.exists() else 0
    if have >= expected_size:
        return
    request = urllib.request.Request(url, headers={"User-Agent": "SautiNexa"})
    if have:
        request.add_header("Range", f"bytes={have}-")
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 206:
            have = 0  # the server sent the whole file again
        with target.open("ab" if have else "wb") as file:
            shown = -1
            while block := response.read(1 << 20):
                file.write(block)
                have += len(block)
                percent = have * 100 // expected_size
                if percent // 10 > shown:
                    shown = percent // 10
                    print(f"  {percent}% of {expected_size / 1e6:.0f} MB", flush=True)


def install(model: SpeechModel, models_dir: Path) -> None:
    models_dir.mkdir(parents=True, exist_ok=True)
    download = models_dir / f"{model.archive}.part"
    for attempts_left in (4, 3, 2, 1, 0):
        try:
            fetch(f"{DOWNLOADS}/{model.archive}", download, model.size)
            if download.stat().st_size >= model.size:
                break
            problem = "the connection closed early"
        except (urllib.error.URLError, OSError) as error:
            problem = str(error)
        if not attempts_left:
            raise DownloadError(
                f"The download stopped: {problem}. Check your internet and run this again. "
                "It continues from where it stopped."
            )
        print("  The connection dropped. Trying again...", flush=True)
        time.sleep(3)

    with download.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != model.sha256:
            download.unlink()
            raise DownloadError("The downloaded file was damaged, so it was removed. Run again.")

    # Unpack beside the final place and rename at the end, so a half-unpacked model is never used.
    unpacked = models_dir / f"{model.name}.new"
    shutil.rmtree(unpacked, ignore_errors=True)
    unpacked.mkdir()
    if model.archive.endswith(".onnx"):
        download.replace(unpacked / model.files[0])
    else:
        print("  Unpacking...", flush=True)
        top = model.archive.removesuffix(".tar.bz2")
        with tarfile.open(download, "r:bz2") as archive:
            for member in archive:
                name = member.name.removeprefix(f"{top}/")
                if name not in model.files or not member.isfile():
                    continue
                (unpacked / name).parent.mkdir(exist_ok=True)
                with archive.extractfile(member) as source, (unpacked / name).open("wb") as copy:
                    shutil.copyfileobj(source, copy)
        download.unlink()
    if model is KISWAHILI_MODEL:
        use_latin_letters_only(unpacked)
    shutil.rmtree(model.folder(models_dir), ignore_errors=True)
    unpacked.replace(model.folder(models_dir))


def needed(settings: Settings) -> tuple[SpeechModel, ...]:
    return VOICE_DETECTOR, ENGLISH_MODELS[settings.english_model], KISWAHILI_MODEL


def main() -> int:
    settings = Settings()
    for model in needed(settings):
        if model.installed(settings.models_dir):
            print(f"{model.description}: already installed")
            continue
        print(f"{model.description}: downloading", flush=True)
        try:
            install(model, settings.models_dir)
        except DownloadError as error:
            print(error)
            return 1

    # Proves that speech recognition works on this computer, before any microphone is involved.
    # The recording is in English, because the Kiswahili model comes with no Kiswahili one.
    from app.speech.engine import SpeechEngine, SpeechError, read_wav

    engine = SpeechEngine(settings)
    english = ENGLISH_MODELS[settings.english_model].folder(settings.models_dir)
    audio = read_wav(english / "test_wavs/0.wav")[:68_000]  # the first sentence is enough
    names = {"en": "English", "sw": "Kiswahili", "auto": "Automatic"}
    for listen, name in names.items():
        try:
            engine.load(listen)
            started = time.perf_counter()
            heard = engine.transcribe(audio, listen)
        except SpeechError as error:
            print(error)
            return 1
        speed = len(audio) / 16_000 / (time.perf_counter() - started)
        text = " ".join(line.text for line in heard.lines)
        print(f"\n{name} listening heard the test recording as: {text}")
        print(f"This computer transcribes {speed:.1f} times faster than people speak.")
        if speed < 1.5:
            print("That is slow. Live text may fall behind during a long sermon.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
