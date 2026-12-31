from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from safegate.core.geometry import Box
from safegate.telegram_alerts import CameraTelegram


def warning(track=1, value="missing", label="gloves"):
    return SimpleNamespace(track_id=track, states={label: value},
                           person=SimpleNamespace(box=Box(0, 0, 1, 1)))


@pytest.mark.parametrize("different_warning", [warning(2), warning(label="hardhat")])
def test_telegram_global_rate_limit(monkeypatch, different_warning):
    clock = [100.]
    monkeypatch.setattr("safegate.telegram_alerts.monotonic", lambda: clock[0])
    channel = CameraTelegram("123:fake", "-123")
    channel.submit(b"frame", "stream", [warning()])
    for _ in range(20):
        channel.submit(b"frame", "stream", [warning(), different_warning])
    assert channel.queue.qsize() == 1
    clock[0] += 9
    channel.submit(b"other frame", "stream", [different_warning])
    assert channel.queue.qsize() == 1
    clock[0] += 1
    channel.submit(b"other frame", "stream", [different_warning])
    assert channel.queue.qsize() == 2


def test_telegram_repeats_same_violation_after_three_minutes(monkeypatch):
    clock = [100.]
    monkeypatch.setattr("safegate.telegram_alerts.monotonic", lambda: clock[0])
    channel = CameraTelegram("123:fake", "-123")
    channel.submit(b"frame", "stream", [warning()])
    assert channel.queue.qsize() == 1
    clock[0] += 179
    channel.submit(b"other frame", "stream", [warning()])
    assert channel.queue.qsize() == 1
    clock[0] += 1
    channel.submit(b"new", "stream", [warning()])
    assert channel.queue.qsize() == 2


def test_unknown_or_missing_track_never_sends():
    channel = CameraTelegram("123:fake", "-123")
    channel.submit(b"frame", "stream", [warning(value="unknown"), warning(None)])
    assert channel.queue.empty()


def test_photo_crops_and_masks_upper_half():
    image = BytesIO()
    Image.new("RGB", (100, 100), "white").save(image, format="JPEG")
    result = CameraTelegram.photo(image.getvalue(), [.2, .2, .8, .8])
    with Image.open(BytesIO(result)) as photo:
        assert photo.size == (60, 60)
        assert max(photo.getpixel((10, 10))) < 10
        assert min(photo.getpixel((10, 50))) > 240


def test_consent_is_required(monkeypatch):
    monkeypatch.delenv("SAFEGATE_TELEGRAM_PHOTO_CONSENT", raising=False)
    with pytest.raises(ValueError, match="CONSENT"):
        CameraTelegram.from_environment()


def test_worker_sends_identical_redacted_photo_only_once(monkeypatch):
    from threading import Event
    channel = CameraTelegram("123:fake", "-123")
    sent = []
    finished = Event()
    monkeypatch.setattr(channel, "photo", lambda *a: b"same-redacted-jpeg")
    def send(image, caption):
        sent.append((image, caption))
        finished.set()
    monkeypatch.setattr(channel, "_send", send)
    channel.queue.put((b"a", [0, 0, 1, 1], "first"))
    channel.queue.put((b"b", [0, 0, 1, 1], "duplicate"))
    with channel:
        assert finished.wait(2)
        # A sentinel processed after the duplicate avoids timing-based assertions.
        original = channel.photo
        def stop_after(*a):
            channel.stop.set()
            return original(*a)
        monkeypatch.setattr(channel, "photo", stop_after)
        channel.queue.put((b"c", [0, 0, 1, 1], "sentinel"))
        channel.thread.join(timeout=2)
    assert len(sent) == 1
