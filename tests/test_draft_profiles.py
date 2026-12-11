import json
import shutil
from types import SimpleNamespace
from pathlib import Path

import pytest


def test_windows_draft_asset_path_keeps_drive_root():
    from save_draft_impl import build_asset_path

    path = build_asset_path(
        r"D:\CapCut Drafts",
        "draft-1",
        "video",
        "clip.mp4",
    )

    assert path == r"D:\CapCut Drafts\draft-1\assets\video\clip.mp4"


def test_shared_draft_asset_path_keeps_drive_root():
    from util import build_draft_asset_path

    assert build_draft_asset_path(
        r"D:\CapCut Drafts",
        "draft-1",
        "image",
        "cover.png",
    ) == r"D:\CapCut Drafts\draft-1\assets\image\cover.png"


def test_save_draft_writes_to_requested_draft_folder(tmp_path, monkeypatch):
    import save_draft_impl
    from draft_cache import DRAFT_CACHE
    from draft_profiles import get_draft_profile
    from save_task_cache import create_task

    draft_id = "draft-target-folder"
    payload = {"tracks": [], "materials": {}, "duration": 0}
    project_draft_dir = Path(save_draft_impl.__file__).resolve().parent / draft_id
    if project_draft_dir.exists():
        shutil.rmtree(project_draft_dir)

    script = SimpleNamespace(
        materials=SimpleNamespace(audios=[], videos=[]),
        tracks={},
        dumps=lambda profile=None: json.dumps(payload),
    )
    DRAFT_CACHE[draft_id] = script
    create_task(draft_id)

    monkeypatch.setattr(save_draft_impl, "get_draft_profile", lambda: get_draft_profile("capcut_legacy"))
    monkeypatch.setattr(save_draft_impl, "update_media_metadata", lambda script, task_id=None: None)

    save_draft_impl.save_draft_background(draft_id, str(tmp_path), draft_id)

    assert (tmp_path / draft_id / "draft_info.json").exists()
    assert not project_draft_dir.exists()
