import threading
import time

import pytest

from app.speech import models
from app.speech.manager import ModelError, ModelManager
from tests.fakes import listen, read_until_closed
from tests.test_speech_models import fake_internet, make_download


@pytest.fixture
def download(monkeypatch):
    data, model = make_download()
    fake_internet(monkeypatch, data)
    return model


@pytest.fixture
def lock():
    return threading.Lock()


@pytest.fixture
def unloads():
    return []


@pytest.fixture
def manager(tmp_path, download, lock, unloads):
    return ModelManager(tmp_path / "models", lambda: unloads.append(1), lock, [download])


def wait(manager, name="speech"):
    progress = manager.progress[name]
    until = time.monotonic() + 10
    while progress.task:
        assert time.monotonic() < until, "It did not end"
        time.sleep(0.01)
    return progress


def test_a_model_is_downloaded_from_the_page(manager, download, unloads):
    manager.download("speech")
    progress = wait(manager)
    assert progress.good and "ready" in progress.message
    assert download.installed(manager.folder)
    assert unloads  # so that the next Start listening opens the new files


def test_a_failed_download_is_explained_and_can_be_repeated(manager, monkeypatch, download):
    working = models.urllib.request.urlopen

    def offline(request, timeout):
        raise models.urllib.error.URLError("no connection")

    monkeypatch.setattr(models.urllib.request, "urlopen", offline)
    manager.download("speech")
    progress = wait(manager)
    assert progress.good is False and "Check your internet" in progress.message

    monkeypatch.setattr(models.urllib.request, "urlopen", working)
    manager.download("speech")
    assert wait(manager).good


def test_a_download_does_not_replace_a_model_in_use(manager, download, lock):
    with lock:  # as while listening
        manager.download("speech")
        time.sleep(0.2)
        assert manager.progress["speech"].task == "downloading"
        assert not download.installed(manager.folder)
    assert wait(manager).good


def test_a_full_disk_is_explained(tmp_path, monkeypatch, download):
    monkeypatch.setattr(models, "free_space", lambda folder: 0)
    with pytest.raises(models.DownloadError, match="disk is too full"):
        models.install(download, tmp_path)


def test_damage_is_found_without_internet(manager, monkeypatch, download):
    hashes = [models.hashlib.sha256(b"hello").hexdigest()] * 2
    model = models.SpeechModel(**{**vars(download), "file_sha256": tuple(hashes)})
    manager.models["speech"] = model
    manager.download("speech")
    wait(manager)
    manager.check("speech")
    assert wait(manager).good

    (manager.folder / "speech/tokens.txt").write_bytes(b"hellO")
    manager.check("speech")
    progress = wait(manager)
    assert progress.good is False and "damaged" in progress.message


def test_a_needed_model_cannot_be_removed(manager):
    with pytest.raises(ModelError, match="cannot listen without"):
        manager.remove("speech")


def test_the_english_model_can_be_removed(client, settings, service, speech):
    folder = models.ENGLISH_MODEL.folder(settings.models_dir)
    for name in models.ENGLISH_MODEL.files:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b"x")
    address = f"/api/models/{models.ENGLISH_MODEL.name}"

    with listen(client, service) as socket:
        socket.receive_json()
        assert "Press Stop" in client.delete(address).json()["detail"]
        socket.send_text("stop")
        read_until_closed(socket)
    assert folder.exists()

    [english] = [m for m in client.delete(address).json()["models"] if m["removable"]]
    assert not english["installed"] and not folder.exists()


def test_old_models_can_be_cleared(client, settings):
    old = settings.models_dir / "whisper-base"
    old.mkdir(parents=True)
    (old / "base-encoder.int8.onnx").write_bytes(bytes(1000))
    assert client.get("/api/models").json()["old_files"] == 1000
    assert client.delete("/api/models/old-files").json()["old_files"] == 0
    assert not old.exists()


def test_an_unknown_model_is_refused(client):
    assert client.put("/api/models/other/download").status_code == 409
    assert client.delete("/api/models/..").status_code in (404, 405)


@pytest.mark.skipif(
    not all(m.installed(models.Settings().models_dir) for m in models.NEEDED),
    reason="The speech models are not installed",
)
def test_the_real_models_are_undamaged():
    for model in models.NEEDED:
        assert model.undamaged(models.Settings().models_dir), model.name
