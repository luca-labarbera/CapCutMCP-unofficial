import json
import math
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import capcut_draft as draft
from capcut_local import (
    capcut_projects_dir, check_project_name, read_json, register_draft, write_json,
    write_project_meta,
)
from draft_profiles import get_draft_profile
from multi_timeline import write_timeline_layout


def _microseconds(seconds):
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"Invalid time: {seconds}")
    return round(seconds * 1_000_000)


def _probe_video(path):
    command = [
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,duration:stream_disposition=attached_pic:format=duration",
        "-of", "json", str(path),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15, check=True)
    except FileNotFoundError as e:
        raise ValueError("ffprobe was not found on PATH. Install FFmpeg.") from e
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        raise ValueError(f"Could not read the video {path}: {e.stderr or e}") from e
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError(f"No video stream found in {path}")
    duration = video.get("duration")
    if duration in (None, "N/A"):
        duration = data.get("format", {}).get("duration", 0)
    if _microseconds(float(duration)) <= 0:
        raise ValueError(f"No usable video duration for {path}")
    material = draft.Video_material(
        "video", path=str(path), duration=float(duration), width=video["width"], height=video["height"],
    )
    # CapCut's exported name-derived ID would collide on files with the same basename.
    material.material_id = uuid.uuid4().hex
    return material, any(stream["codec_type"] == "audio" for stream in streams)


def create_reels(project_name, reels, output_folder=None, register_in_capcut=False,
                 width=1080, height=1920, validate_only=False):
    check_project_name(project_name)
    names = [reel["name"] for reel in reels]
    if not names or any(not name.strip() for name in names) or len(set(names)) != len(names):
        raise ValueError("Provide at least one reel, with a unique name for each timeline.")
    if register_in_capcut and output_folder is not None:
        raise ValueError("Choose one destination: output_folder or register_in_capcut.")
    if register_in_capcut:
        output = capcut_projects_dir() / project_name
    elif output_folder is not None:
        output = Path(output_folder).expanduser().resolve(strict=True) / project_name
    elif not validate_only:
        raise ValueError("Set output_folder or register_in_capcut=true.")
    else:
        output = None
    if output is not None and (output.exists() or output.is_symlink()):
        raise FileExistsError(f"A project already exists at {output}")

    profile = get_draft_profile("capcut_legacy")
    media = {}
    entries, bodies, summary = [], [], []
    now = time.time_ns() // 1000
    for reel in reels:
        name = reel["name"]
        script = draft.Script_file(width, height)
        script.add_track(draft.Track_type.video, "Video")
        timeline_start = 0
        cuts = []
        for clip in reel["clips"]:
            path = Path(clip["path"]).expanduser()
            if not path.is_absolute() or not path.is_file():
                raise ValueError(f"{name}: provide the absolute path to an existing local video: {path}")
            path = path.resolve()
            if path not in media:
                media[path] = _probe_video(path)
            material, _ = media[path]
            start, end = _microseconds(clip["start"]), _microseconds(clip["end"])
            if not 0 <= start < end <= material.duration:
                raise ValueError(f"{name}: clip {clip['start']}–{clip['end']} s exceeds the source duration "
                                 f"of {path.name} ({material.duration / 1e6:g} s).")
            length = end - start
            script.add_segment(draft.Video_segment(
                material, draft.Timerange(timeline_start, length),
                source_timerange=draft.Timerange(start, length), speed=1.0,
            ), "Video")
            cuts.append({"path": str(path), "source_start": start / 1e6, "source_end": end / 1e6,
                         "timeline_start": timeline_start / 1e6})
            timeline_start += length

        title = reel.get("title")
        if title:
            title_start, title_end = _microseconds(title["start"]), _microseconds(title["end"])
            if not title_start < title_end <= timeline_start:
                raise ValueError(f"{name}: the title must fit within the reel duration.")
            script.add_track(draft.Track_type.text, "Title", relative_index=1)
            script.add_segment(draft.Text_segment(
                title["text"], draft.Timerange(title_start, title_end - title_start),
                style=draft.Text_style(size=9, bold=True, align=1),
                clip_settings=draft.Clip_settings(transform_y=0.58),
            ), "Title")

        cues = 0
        srt_path = reel.get("srt_path")
        if srt_path:
            srt = Path(srt_path).expanduser()
            if not srt.is_absolute() or not srt.is_file():
                raise ValueError(f"{name}: local SRT file not found: {srt}")
            script.import_srt(str(srt), "Captions", text_style=draft.Text_style(size=7, align=1))
            segments = script.tracks["Captions"].segments
            cues = len(segments)
            if not cues or any(s.target_timerange.duration <= 0 for s in segments) or script.duration > timeline_start:
                raise ValueError(f"{name}: SRT cues must fit within the reel duration.")

        timeline_id = str(uuid.uuid4()).upper()
        body = json.loads(script.dumps(profile))
        body.update(id=timeline_id, name=name, create_time=now, update_time=now)
        body["canvas_config"]["ratio"] = "9:16" if height > width else "16:9" if width > height else "1:1"
        for video in body["materials"]["videos"]:
            _, video["has_audio"] = media[Path(video["path"])]
        bodies.append(body)
        entries.append({"id": timeline_id, "name": name, "create_time": now, "update_time": now,
                        "is_marked_delete": False})
        summary.append({"name": name, "duration_seconds": timeline_start / 1e6, "clips": cuts,
                        "caption_cues": cues, "has_title": bool(title)})

    result = {"project_name": project_name, "timelines": summary, "media_files": len(media),
              "copied_media_bytes": 0, "registered": False, "draft_path": None}
    if validate_only:
        return result
    output.mkdir()
    try:
        source = Path(__file__).resolve().parent / profile.template_dir
        shutil.copytree(source, output, dirs_exist_ok=True, ignore=shutil.ignore_patterns(
            "draft_info.json", "draft_info.json.bak", "template.tmp", "template-2.tmp",
        ))
        for entry, body in zip(entries, bodies):
            folder = output / "Timelines" / entry["id"]
            folder.mkdir(parents=True)
            write_json(folder / "draft_info.json", body)
        content = output / "draft_info.json"
        write_json(content, bodies[0])
        write_timeline_layout(output, entries, now)
        meta = write_project_meta(output, content, project_name, now)
        if register_in_capcut:
            register_draft(output, content, meta)
    except Exception:
        shutil.rmtree(output)
        raise
    return {**result, "draft_path": str(output), "registered": register_in_capcut}


def _timeline_folder(timeline_id):
    uuid.UUID(timeline_id)
    return timeline_id


def inspect_draft(draft_path):
    folder = Path(draft_path).expanduser().resolve(strict=True)
    manifest = folder / "Timelines/project.json"
    if manifest.is_file():
        sources = [(entry["name"], folder / "Timelines" / _timeline_folder(entry["id"]) / "draft_info.json")
                   for entry in read_json(manifest)["timelines"] if not entry.get("is_marked_delete")]
    else:
        sources = [(folder.name, folder / "draft_info.json")]
    timelines = []
    for name, path in sources:
        body = read_json(path)
        media = sorted({item["path"] for group in ("videos", "audios")
                        for item in body["materials"].get(group, []) if item.get("path")})
        timelines.append({"name": name, "duration_seconds": body["duration"] / 1e6,
                          "tracks": [{"name": track.get("name", ""), "type": track["type"],
                                      "segments": len(track["segments"])} for track in body["tracks"]],
                          "media_paths": media, "missing_media": [p for p in media if not Path(p).is_file()]})
    return {"draft_path": str(folder), "timelines": timelines}
