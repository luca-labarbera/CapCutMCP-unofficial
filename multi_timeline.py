import json
import shutil
import time
import uuid
from pathlib import Path


def write_timeline_layout(output, entries, now):
    ids = [entry["id"] for entry in entries]
    names = [entry["name"] for entry in entries]
    project = {'config': {'color_space': 0, 'hdr_vivid': False, 'mixed_track_mode_on': False, 'render_index_track_mode_on': True, 'use_float_render': False}, 'create_time': now, 'id': ids[0], 'main_timeline_id': ids[0], 'timelines': entries, 'update_time': now, 'version': 0}
    (output / 'Timelines' / 'project.json').write_text(json.dumps(project, ensure_ascii=False))
    layout = {'dockItems': [{'dockIndex': 0, 'ratio': 1, 'timelineIds': ids, 'timelineNames': names}], 'layoutOrientation': 1}
    (output / 'timeline_layout.json').write_text(json.dumps(layout, ensure_ascii=False))


def combine_timelines(draft_paths, output_path, names):
    sources = [Path(path).resolve() for path in draft_paths]
    output = Path(output_path).resolve()
    if len(sources) < 2 or len(names) != len(sources) or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError('Provide at least two drafts and one nonempty name per draft')
    if output.exists() or any(output == p or p in output.parents or output in p.parents for p in sources):
        raise ValueError('Output must be a new directory outside all source drafts')
    if any(not (p / 'draft_info.json').is_file() or (p / 'Timelines').exists() for p in sources):
        raise ValueError('Each source must be a saved single-timeline CapCut draft')

    drafts = [json.loads((p / 'draft_info.json').read_text()) for p in sources]
    ids = [str(uuid.uuid4()).upper() for _ in sources]
    now = time.time_ns() // 1000
    output.mkdir()
    try:
        shutil.copytree(sources[0], output, dirs_exist_ok=True)
        timeline_root = output / 'Timelines'
        entries = []
        for i, (source, data, timeline_id, name) in enumerate(zip(sources, drafts, ids, names)):
            folder = timeline_root / timeline_id
            folder.mkdir(parents=True)
            asset_root = output if i == 0 else folder
            if i and (source / 'assets').exists():
                shutil.copytree(source / 'assets', asset_root / 'assets')
            # shortcut: only paths inside the draft's assets are relocated; other media must remain accessible
            encoded = json.dumps(data, ensure_ascii=False).replace(str(source / 'assets'), str(asset_root / 'assets'))
            data = json.loads(encoded)
            data['id'] = timeline_id
            (folder / 'draft_info.json').write_text(json.dumps(data, ensure_ascii=False))
            if i == 0:
                (output / 'draft_info.json').write_text(json.dumps(data, ensure_ascii=False))
                meta_path = output / 'draft_meta_info.json'
                if meta_path.exists():
                    meta = json.loads(meta_path.read_text())
                    meta.update(draft_id=str(uuid.uuid4()).upper(), draft_name=output.name, draft_fold_path=str(output), draft_root_path=str(output.parent), tm_duration=data.get('duration', 0), tm_draft_create=now, tm_draft_modified=now, cloud_draft_cover=False, cloud_draft_sync=False)
                    meta_path.write_text(json.dumps(meta, ensure_ascii=False))
            entries.append({'create_time': now, 'id': timeline_id, 'is_marked_delete': False, 'name': name, 'update_time': now})
        write_timeline_layout(output, entries, now)
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise
    return {'draft_path': str(output), 'timelines': entries}
