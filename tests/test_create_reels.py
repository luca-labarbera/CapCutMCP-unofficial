import json
import shutil
import subprocess
from pathlib import Path

import pytest

import create_reels
from mcp_server import execute_tool, handle_request


def rpc(name, args):
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": name, "arguments": args}}
    result = json.loads(handle_request(json.dumps(request)))["result"]
    return result["isError"], json.loads(result["content"][0]["text"])


@pytest.fixture()
def example(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg is required for the local-video test")
    video = tmp_path / "source.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=25", "-t", "8",
         "-c:v", "libx264", str(video)],
        check=True,
    )
    srt = tmp_path / "demo.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nPrima clip\n\n"
                   "2\n00:00:01,250 --> 00:00:02,500\nSeconda clip\n")
    reels = [
        {"name": "Due tagli", "clips": [
            {"path": str(video), "start": 0.5, "end": 2},
            {"path": str(video), "start": 4, "end": 6},
        ], "title": {"text": "Due estratti", "start": 0, "end": 1.5}, "srt_path": str(srt)},
        {"name": "Taglio singolo", "clips": [{"path": str(video), "start": 2, "end": 4}]},
    ]
    return video, srt, reels


def test_published_skill_example_registers_without_copying_media(tmp_path, example, monkeypatch):
    video, _, reels = example
    probe = create_reels._probe_video
    probes = []
    def record_probe(path):
        probes.append(path)
        return probe(path)
    monkeypatch.setattr(create_reels, "_probe_video", record_probe)

    library = tmp_path / "library"
    library.mkdir()
    index_path = library / "root_meta_info.json"
    existing = {"draft_id": "keep", "draft_fold_path": str(library / "keep")}
    index_path.write_text(json.dumps({"draft_ids": 9, "all_draft_store": [existing]}))
    monkeypatch.setattr(create_reels, "capcut_projects_dir", lambda: library)

    request = {"project_name": "Prova due reel", "reels": reels, "register_in_capcut": True}
    is_error, response = rpc("create_reels", {**request, "validate_only": True})
    assert not is_error and response["result"]["draft_path"] is None
    assert list(library.iterdir()) == [index_path]
    assert probes == [video.resolve()]

    is_error, response = rpc("create_reels", request)
    assert not is_error
    draft = response["result"]
    output = Path(draft["draft_path"])
    assert draft["registered"] and draft["copied_media_bytes"] == 0
    assert not list(output.rglob("*.mp4"))
    assert [timeline["duration_seconds"] for timeline in draft["timelines"]] == [3.5, 2]
    assert draft["timelines"][0]["caption_cues"] == 2
    assert draft["timelines"][0]["clips"][1]["timeline_start"] == 1.5
    assert probes == [video.resolve(), video.resolve()]

    is_error, response = rpc("inspect_draft", {"draft_path": str(output)})
    assert not is_error
    for timeline in response["result"]["timelines"]:
        assert timeline["media_paths"] == [str(video.resolve())]
        assert not timeline["missing_media"]
    assert sum(t["segments"] for t in response["result"]["timelines"][0]["tracks"]) == 5
    index = json.loads(index_path.read_text())
    assert index["draft_ids"] == 10
    assert index["all_draft_store"][0]["draft_fold_path"] == str(output)
    assert index["all_draft_store"][1] == existing

    assert rpc("create_reels", request)[0]
    assert json.loads(index_path.read_text()) == index


def test_invalid_cut_and_unknown_draft_fail_without_writes(tmp_path, example):
    video, _, reels = example
    reels[0]["clips"][0]["end"] = 100
    is_error, result = rpc("create_reels", {
        "project_name": "Invalid", "output_folder": str(tmp_path), "reels": reels,
    })
    assert is_error and not result["success"]
    assert not (tmp_path / "Invalid").exists()
    assert rpc("add_video", {"video_url": str(video), "draft_id": "unknown"})[0]
    assert rpc("save_draft", {"draft_id": "unknown"})[0]
    assert rpc("get_video_duration", {"video_url": str(tmp_path / "missing.mp4")})[0]


def test_legacy_video_full_duration_and_srt_alias(example):
    video, srt, _ = example
    draft_id = execute_tool("create_draft", {})["result"]["draft_id"]
    assert not rpc("add_video", {"draft_id": draft_id, "video_url": str(video)})[0]
    assert not rpc("add_subtitle", {"draft_id": draft_id, "srt_url": str(srt)})[0]
    from draft_cache import DRAFT_CACHE
    draft = DRAFT_CACHE[draft_id]
    assert draft.tracks["main"].segments[0].target_timerange.duration == 8_000_000
    assert len(draft.tracks["subtitle"].segments) == 2
