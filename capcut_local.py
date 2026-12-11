import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def check_project_name(name):
    if not name or name != name.strip() or name.startswith(".") or any(
        char in "/\\:" or ord(char) < 32 for char in name
    ) or len(name.encode("utf-8")) > 240:
        raise ValueError("project_name must be a valid folder name (up to 240 bytes).")


def capcut_projects_dir():
    if sys.platform != "darwin":
        raise RuntimeError("CapCut Desktop registration is supported on macOS.")
    bases = (Path.home() / "Movies/CapCut", Path.home() / "Library/Application Support/CapCut")
    for base in bases:
        root = base / "User Data/Projects/com.lveditor.draft"
        if (root / "root_meta_info.json").is_file():
            return root.resolve()
    raise FileNotFoundError("CapCut library index not found. Open CapCut Desktop once.")


def write_project_meta(output, content_file, project_name, now):
    meta_path = output / "draft_meta_info.json"
    meta = read_json(meta_path)
    meta.update(
        draft_id=str(uuid.uuid4()).upper(), draft_name=project_name,
        draft_fold_path=str(output), draft_root_path=str(output.parent),
        draft_cover="draft_cover.jpg" if (output / "draft_cover.jpg").is_file() else "",
        draft_need_rename_folder=False, draft_is_invisible=False,
        cloud_draft_cover=False, cloud_draft_sync=False, tm_draft_removed=0,
        tm_draft_create=now, tm_draft_modified=now, tm_duration=read_json(content_file)["duration"],
    )
    write_json(meta_path, meta)
    return meta


def register_draft(output, content_file, meta):
    # This operation is scoped to the Mac CapCut library. The lock coordinates writers from this MCP server.
    import fcntl

    index_path = output.parent / "root_meta_info.json"
    keys = (
        "draft_id", "draft_name", "draft_fold_path", "draft_root_path", "draft_type",
        "tm_duration", "tm_draft_create", "tm_draft_modified", "tm_draft_removed",
        "cloud_draft_cover", "cloud_draft_sync", "draft_is_invisible",
    )
    entry = {key: meta[key] for key in keys}
    entry["draft_json_file"] = str(content_file)
    entry["draft_cover"] = str(output / meta["draft_cover"]) if meta["draft_cover"] else ""
    with (index_path.parent / ".vectcut-register.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for _ in range(3):
            previous = index_path.read_bytes()
            index = json.loads(previous)
            drafts = index["all_draft_store"]
            if any(row.get("draft_fold_path") == str(output) for row in drafts):
                raise FileExistsError(f"The project already exists in the CapCut library: {output.name}")
            drafts.insert(0, entry)
            if type(index.get("draft_ids")) is int:
                # CapCut also uses this field as an incrementing counter.
                index["draft_ids"] = max(index["draft_ids"] + 1, len(drafts))
            fd, temporary = tempfile.mkstemp(prefix=".vectcut-index-", dir=index_path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    os.fchmod(file.fileno(), index_path.stat().st_mode & 0o777)
                    json.dump(index, file, ensure_ascii=False)
                    file.flush()
                    os.fsync(file.fileno())
                if index_path.read_bytes() == previous:
                    os.replace(temporary, index_path)
                    return
            finally:
                Path(temporary).unlink(missing_ok=True)
    raise RuntimeError("CapCut is updating the draft index. Try again.")


def install_saved_draft(source, name):
    check_project_name(name)
    source = Path(source).resolve(strict=True)
    output = capcut_projects_dir() / name
    content = source / "draft_info.json"
    if not content.is_file():
        raise ValueError("Local registration requires a CapCut draft_info.json file.")
    output.mkdir()
    try:
        shutil.copytree(source, output, dirs_exist_ok=True)
        content = output / content.name
        # Saved legacy drafts keep their collected media alongside the project being installed.
        original_assets = json.dumps(str(source / "assets"), ensure_ascii=False)[1:-1]
        installed_assets = json.dumps(str(output / "assets"), ensure_ascii=False)[1:-1]
        for filename in ("draft_info.json", "draft_info.json.bak", "template.tmp", "template-2.tmp"):
            path = output / filename
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(original_assets.encode(), installed_assets.encode()))
        meta = write_project_meta(output, content, name, time.time_ns() // 1000)
        register_draft(output, content, meta)
    except Exception:
        shutil.rmtree(output)
        raise
    return str(output)
