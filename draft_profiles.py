import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class DraftProfile:
    name: str
    template_dir: str
    content_file: str
    content_mirrors: tuple[str, ...] = ()
    is_capcut_env: bool = True
    platform: Optional[Dict[str, object]] = None


CAPCUT_PLATFORM = {
    "app_id": 359289,
    "app_source": "cc",
    "app_version": "6.5.0",
    "device_id": "c4ca4238a0b923820dcc509a6f75849b",
    "hard_disk_id": "307563e0192a94465c0e927fbc482942",
    "mac_address": "c3371f2d4fb02791c067ce44d8fb4ed5",
    "os": "mac",
    "os_version": "15.5",
}
_CAPCUT = DraftProfile(name="capcut_legacy", template_dir="template", content_file="draft_info.json",
                       platform=CAPCUT_PLATFORM)


def get_draft_profile(name: Optional[str] = None) -> DraftProfile:
    if name not in (None, "capcut", "capcut_legacy"):
        raise ValueError(f"Unknown CapCut draft profile: {name}")
    return _CAPCUT


def get_template_dir(name: Optional[str] = None) -> str:
    return get_draft_profile(name).template_dir


def write_profile_content(profile: DraftProfile, draft_dir: os.PathLike, content: str) -> List[Path]:
    draft_path = Path(draft_dir)
    written: List[Path] = []
    content_data = json.loads(content)

    # Auto-adjust canvas_config ratio based on dimensions
    canvas_cfg = content_data.get("canvas_config", {})
    w = canvas_cfg.get("width", content_data.get("width", 1080))
    h = canvas_cfg.get("height", content_data.get("height", 1920))
    if canvas_cfg.get("ratio") in ("original", None, ""):
        if h > w:
            canvas_cfg["ratio"] = "9:16"
        elif w > h:
            canvas_cfg["ratio"] = "16:9"
        elif w == h:
            canvas_cfg["ratio"] = "1:1"
    content_data["canvas_config"] = canvas_cfg
    content = json.dumps(content_data, ensure_ascii=False, indent=2)

    # Remove any stale .locked files in draft directory
    try:
        lock_file = draft_path / ".locked"
        if lock_file.exists():
            lock_file.unlink()
    except Exception:
        pass

    targets = [profile.content_file, *profile.content_mirrors]
    for relative_path in targets:
        path = draft_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(path)

    return written
