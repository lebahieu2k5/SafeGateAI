from pathlib import Path

from fastapi.testclient import TestClient

from safegate.vision.media_web import create_media_app


def test_recorded_audio_is_served_without_model_or_external_service(tmp_path: Path):
    (tmp_path / "audio").mkdir()
    fixture = b"ID3 synthetic fixture, not playable audio"
    (tmp_path / "audio/missing_gloves.mp3").write_bytes(fixture)
    with TestClient(create_media_app(tmp_path), base_url="http://127.0.0.1:8766") as client:
        response = client.get("/assets/audio/missing_gloves.mp3")
        assert response.status_code == 200
        assert response.content == fixture
        assert client.get("/assets/audio/not_provided.mp3").status_code == 404