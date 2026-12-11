#!/usr/bin/env python3
"""
CapCutMCP-unofficial

"""

import sys
import os
import json
import traceback
import io
import contextlib
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
from jsonschema import Draft202012Validator
from reel_schemas import REEL_TOOLS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from create_draft import get_or_create_draft
    from create_reels import create_reels, inspect_draft
    from capcut_local import install_saved_draft
    from draft_cache import DRAFT_CACHE
    from add_text_impl import add_text_impl
    from add_video_track import add_video_track
    from add_audio_track import add_audio_track
    from add_image_impl import add_image_impl
    from add_subtitle_impl import add_subtitle_impl
    from add_effect_impl import add_effect_impl
    from add_sticker_impl import add_sticker_impl
    from add_video_keyframe_impl import add_video_keyframe_impl
    from get_duration_impl import get_video_duration
    from save_draft_impl import save_draft_impl
    from multi_timeline import combine_timelines
    from capcut_draft.text_segment import TextStyleRange
    CAPCUT_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import CapCut modules: {e}", file=sys.stderr)
    CAPCUT_AVAILABLE = False

TOOLS = [
    {
        "name": "create_draft",
        "description": "Create an empty draft. Use its ID for subsequent edits in this MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."}
            }
        }
    },
    {
        "name": "add_video",
        "description": "Add a clip to an existing draft. For local multi-reel editing use create_reels.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_url": {"type": "string", "description": "Absolute path or URL of the video source."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "start": {"type": "number", "default": 0, "description": "Start inside the source, in seconds."},
                "end": {"type": "number", "description": "End inside the source, in seconds. Omit to use the file duration."},
                "target_start": {"type": "number", "default": 0, "description": "Placement on the draft timeline, in seconds."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."},
                "transform_x": {"type": "number", "default": 0, "description": "Transform x."},
                "transform_y": {"type": "number", "default": 0, "description": "Transform y."},
                "scale_x": {"type": "number", "default": 1, "description": "Scale x."},
                "scale_y": {"type": "number", "default": 1, "description": "Scale y."},
                "speed": {"type": "number", "default": 1.0, "description": "Playback speed multiplier."},
                "track_name": {"type": "string", "default": "main", "description": "Name of the timeline track."},
                "volume": {"type": "number", "default": 1.0, "description": "Audio volume multiplier."},
                "transition": {"type": "string", "description": "Transition."},
                "transition_duration": {"type": "number", "default": 0.5, "description": "Transition duration."},
                "mask_type": {"type": "string", "description": "Mask type."},
                "background_blur": {"type": "integer", "description": "Background blur level from 1 to 4."}
            },
            "required": ["video_url"]
        }
    },
    {
        "name": "add_audio",
        "description": "Add a source audio clip or music to an existing draft.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "audio_url": {"type": "string", "description": "Absolute path or URL of the audio source."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "start": {"type": "number", "default": 0, "description": "Start inside the source, in seconds."},
                "end": {"type": "number", "description": "End inside the source, in seconds. Omit to use the file duration."},
                "target_start": {"type": "number", "default": 0, "description": "Placement on the draft timeline, in seconds."},
                "volume": {"type": "number", "default": 1.0, "description": "Audio volume multiplier."},
                "speed": {"type": "number", "default": 1.0, "description": "Playback speed multiplier."},
                "track_name": {"type": "string", "default": "audio_main", "description": "Name of the timeline track."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."}
            },
            "required": ["audio_url"]
        }
    },
    {
        "name": "add_image",
        "description": "Place an image over a time range in an existing draft.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_url": {"type": "string", "description": "Absolute path or URL of the image source."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "start": {"type": "number", "default": 0, "description": "Start time in seconds."},
                "end": {"type": "number", "default": 3.0, "description": "End time in seconds."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."},
                "transform_x": {"type": "number", "default": 0, "description": "Transform x."},
                "transform_y": {"type": "number", "default": 0, "description": "Transform y."},
                "scale_x": {"type": "number", "default": 1, "description": "Scale x."},
                "scale_y": {"type": "number", "default": 1, "description": "Scale y."},
                "track_name": {"type": "string", "default": "main", "description": "Name of the timeline track."},
                "intro_animation": {"type": "string", "description": "Intro animation."},
                "outro_animation": {"type": "string", "description": "Outro animation."},
                "transition": {"type": "string", "description": "Transition."},
                "mask_type": {"type": "string", "description": "Mask type."}
            },
            "required": ["image_url"]
        }
    },
    {
        "name": "add_text",
        "description": "Place an editable text overlay on the timeline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text."},
                "start": {"type": "number", "description": "Start time in seconds."},
                "end": {"type": "number", "description": "End time in seconds."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "font_color": {"type": "string", "default": "#ffffff", "description": "Font color."},
                "font_size": {"type": "number", "default": 8.0, "description": "Font size."},
                "shadow_enabled": {"type": "boolean", "default": False, "description": "Shadow enabled."},
                "shadow_color": {"type": "string", "default": "#000000", "description": "Shadow color."},
                "shadow_alpha": {"type": "number", "default": 0.9, "description": "Shadow alpha."},
                "shadow_angle": {"type": "number", "default": -45.0, "description": "Shadow angle."},
                "shadow_distance": {"type": "number", "default": 5.0, "description": "Shadow distance."},
                "shadow_smoothing": {"type": "number", "default": 0.15, "description": "Shadow smoothing."},
                "background_color": {"type": "string", "description": "Background color."},
                "background_alpha": {"type": "number", "default": 0.0, "description": "Background alpha."},
                "background_style": {"type": "integer", "default": 1, "description": "Background style."},
                "background_round_radius": {"type": "number", "default": 0.0, "description": "Background round radius."},
                "text_styles": {"type": "array", "description": "Text styles."}
            },
            "required": ["text", "start", "end"]
        }
    },
    {
        "name": "add_subtitle",
        "description": "Import an SRT into an existing draft as editable text cues.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "srt_path": {"type": "string", "description": "Absolute SRT path, HTTP(S) URL, or inline SRT text."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "track_name": {"type": "string", "default": "subtitle", "description": "Name of the timeline track."},
                "time_offset": {"type": "number", "default": 0, "description": "Offset from the subtitle timestamps in seconds."},
                "font": {"type": "string", "description": "Font."},
                "font_size": {"type": "number", "default": 8.0, "description": "Font size."},
                "font_color": {"type": "string", "default": "#FFFFFF", "description": "Font color."},
                "bold": {"type": "boolean", "default": False, "description": "Bold."},
                "italic": {"type": "boolean", "default": False, "description": "Italic."},
                "underline": {"type": "boolean", "default": False, "description": "Underline."},
                "border_width": {"type": "number", "default": 0.0, "description": "Border width."},
                "border_color": {"type": "string", "default": "#000000", "description": "Border color."},
                "background_color": {"type": "string", "default": "#000000", "description": "Background color."},
                "background_alpha": {"type": "number", "default": 0.0, "description": "Background alpha."},
                "transform_x": {"type": "number", "default": 0.0, "description": "Transform x."},
                "transform_y": {"type": "number", "default": -0.8, "description": "Transform y."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."}
            },
            "required": ["srt_path"]
        }
    },
    {
        "name": "add_effect",
        "description": "Apply a CapCut effect over a timeline range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "effect_type": {"type": "string", "description": "Effect type."},
                "effect_category": {"type": "string", "enum": ["scene", "character"], "default": "scene", "description": "Effect category the effect_type is looked up in"},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "start": {"type": "number", "default": 0, "description": "Start time in seconds."},
                "end": {"type": "number", "default": 3.0, "description": "End time in seconds."},
                "track_name": {"type": "string", "default": "effect_01", "description": "Name of the timeline track."},
                "params": {"type": "array", "description": "Params."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."}
            },
            "required": ["effect_type"]
        }
    },
    {
        "name": "add_sticker",
        "description": "Place a CapCut sticker using its resource ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "resource_id": {"type": "string", "description": "Resource id."},
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "start": {"type": "number", "description": "Start time in seconds."},
                "end": {"type": "number", "description": "End time in seconds."},
                "transform_x": {"type": "number", "default": 0, "description": "Transform x."},
                "transform_y": {"type": "number", "default": 0, "description": "Transform y."},
                "scale_x": {"type": "number", "default": 1.0, "description": "Scale x."},
                "scale_y": {"type": "number", "default": 1.0, "description": "Scale y."},
                "alpha": {"type": "number", "default": 1.0, "description": "Alpha."},
                "rotation": {"type": "number", "default": 0.0, "description": "Rotation."},
                "track_name": {"type": "string", "default": "sticker_main", "description": "Name of the timeline track."},
                "width": {"type": "integer", "default": 1080, "description": "Canvas width in pixels."},
                "height": {"type": "integer", "default": 1920, "description": "Canvas height in pixels."}
            },
            "required": ["resource_id", "start", "end"]
        }
    },
    {
        "name": "add_video_keyframe",
        "description": "Add either one keyframe or a batch of keyframes to a video track.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "track_name": {"type": "string", "default": "main", "description": "Name of the timeline track."},
                "property_type": {"type": "string", "description": "Keyframe property, for example position_x, scale_x, rotation or alpha."},
                "time": {"type": "number", "default": 0.0, "description": "Time."},
                "value": {"type": "string", "description": "Value."},
                "property_types": {"type": "array", "description": "Property types."},
                "times": {"type": "array", "description": "Times."},
                "values": {"type": "array", "description": "Values."}
            }
        }
    },
    {
        "name": "get_video_duration",
        "description": "Probe the media duration in seconds using ffprobe.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "video_url": {"type": "string", "description": "Absolute path or URL of the video source."}
            },
            "required": ["video_url"]
        }
    },
    {
        "name": "combine_timelines",
        "description": "Combine saved single-timeline CapCut drafts into a new project with multiple named timelines. Source drafts remain unchanged.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_paths": {"type": "array", "items": {"type": "string"}, "minItems": 2},
                "output_path": {"type": "string", "description": "New output directory, outside the source drafts"},
                "names": {"type": "array", "items": {"type": "string"}, "minItems": 2}
            },
            "required": ["draft_paths", "output_path", "names"]
        }
    },
    {
        "name": "save_draft",
        "description": "Save an existing draft. Set auto_deploy to register it in the local Mac CapCut library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_id": {"type": "string", "description": "ID returned by create_draft in this MCP session."},
                "project_name": {"type": "string", "description": "Name to use in CapCut when auto_deploy is true."},
                "draft_folder": {"type": "string", "description": "Folder to generate the draft in (default: the repo directory)"},
                "auto_deploy": {"type": "boolean", "default": False, "description": "Register the draft in the macOS CapCut Desktop library."}
            },
            "required": ["draft_id"]
        }
    }
] + REEL_TOOLS

for tool in TOOLS:
    schema = tool["inputSchema"]
    fields = schema["properties"]
    if "draft_id" in fields and "draft_id" not in schema.setdefault("required", []):
        schema["required"].append("draft_id")
    for field in ("width", "height"):
        if field in fields:
            fields[field]["minimum"] = 1
    for field in ("start", "end", "target_start"):
        if field in fields:
            fields[field]["minimum"] = 0
    if "speed" in fields:
        fields["speed"]["exclusiveMinimum"] = 0

VALIDATORS = {tool["name"]: Draft202012Validator(tool["inputSchema"]) for tool in TOOLS}

@contextlib.contextmanager
def capture_stdout():
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
        yield sys.stdout
    finally:
        sys.stdout = old_stdout

def convert_text_styles(text_styles_data):
    if not text_styles_data:
        return None
    
    try:
        text_style_ranges = []
        for style_dict in text_styles_data:
            style_range = TextStyleRange(
                start=style_dict.get("start", 0),
                end=style_dict.get("end", 0),
                font_size=style_dict.get("font_size"),
                font_color=style_dict.get("font_color"),
                bold=style_dict.get("bold", False),
                italic=style_dict.get("italic", False),
                underline=style_dict.get("underline", False)
            )
            text_style_ranges.append(style_range)
        return text_style_ranges
    except Exception as e:
        print(f"[ERROR] Error converting text_styles: {e}", file=sys.stderr)
        return None

def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if not CAPCUT_AVAILABLE:
            return {"success": False, "error": "CapCut modules not available"}
        if tool_name not in VALIDATORS:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
        if not isinstance(arguments, dict):
            return {"success": False, "error": "Tool arguments must be a JSON object."}
        arguments = dict(arguments)
        if tool_name == "add_subtitle":
            keys = [key for key in ("srt_path", "srt_url", "srt") if key in arguments]
            if len(keys) > 1:
                return {"success": False, "error": "Pass a single subtitle input as srt_path."}
            if keys:
                arguments["srt_path"] = arguments.pop(keys[0])
        error = next(VALIDATORS[tool_name].iter_errors(arguments), None)
        if error is not None:
            field = ".".join(map(str, error.absolute_path))
            return {"success": False, "error": f"{field}: {error.message}" if field else error.message}
        if "draft_id" in arguments and arguments["draft_id"] not in DRAFT_CACHE:
            return {"success": False, "error": f"Draft ID not found in this MCP session: {arguments['draft_id']}"}

        with capture_stdout() as captured:
            if tool_name in ("add_video", "add_audio") and arguments.get("end") is None:
                duration = arguments.get("duration")
                if duration is None:
                    key = "video_url" if tool_name == "add_video" else "audio_url"
                    probe = get_video_duration(arguments[key])
                    if not probe["success"]:
                        return {"success": False, "error": probe["error"]}
                    duration = probe["output"]
                arguments["end"] = duration
                arguments["duration"] = duration
            if "end" in arguments:
                start = arguments.get("start", 0)
                end = arguments["end"]
                if not math.isfinite(start) or not math.isfinite(end) or end <= start:
                    return {"success": False, "error": "end must be greater than start, in seconds."}
            if tool_name == "create_draft":
                draft_id, script = get_or_create_draft(
                    width=arguments.get("width", 1080),
                    height=arguments.get("height", 1920)
                )
                result = {
                    "draft_id": str(draft_id),
                    "width": script.width, "height": script.height,
                }
                
            elif tool_name == "add_video":
                result = add_video_track(**arguments)
                
            elif tool_name == "add_audio":
                result = add_audio_track(**arguments)
                
            elif tool_name == "add_image":
                result = add_image_impl(**arguments)
                
            elif tool_name == "add_text":
                text_styles_converted = None
                if "text_styles" in arguments and arguments["text_styles"]:
                    text_styles_converted = convert_text_styles(arguments["text_styles"])
                    arguments["text_styles"] = text_styles_converted
                
                result = add_text_impl(**arguments)
                
            elif tool_name == "add_subtitle":
                value = arguments["srt_path"]
                if not value.startswith(("http://", "https://")) and "-->" not in value:
                    if not Path(value).expanduser().is_file():
                        return {"success": False, "error": f"SRT file not found: {value}"}
                    arguments["srt_path"] = str(Path(value).expanduser())
                result = add_subtitle_impl(**arguments)
                
            elif tool_name == "add_effect":
                arguments.setdefault("effect_category", "scene")
                result = add_effect_impl(**arguments)
                
            elif tool_name == "add_sticker":
                result = add_sticker_impl(**arguments)
                
            elif tool_name == "add_video_keyframe":
                result = add_video_keyframe_impl(**arguments)
                
            elif tool_name == "get_video_duration":
                duration = get_video_duration(arguments["video_url"])
                if not duration["success"]:
                    return {"success": False, "error": duration["error"]}
                result = {"duration": duration}
                
            elif tool_name == "create_reels":
                result = create_reels(**arguments)

            elif tool_name == "inspect_draft":
                result = inspect_draft(**arguments)

            elif tool_name == "combine_timelines":
                result = combine_timelines(**arguments)

            elif tool_name == "save_draft":
                deploy = arguments.pop("auto_deploy", False)
                project_name = arguments.pop("project_name", None) or arguments["draft_id"]
                save_result = save_draft_impl(**arguments)
                if not save_result["success"]:
                    return save_result
                location = save_result["draft_url"]
                path = Path(location)
                result = {"draft_url": location, "draft_path": None, "registered": False}
                if path.is_dir():
                    result["draft_path"] = str(path.resolve())
                if deploy:
                    try:
                        result["draft_path"] = install_saved_draft(location, project_name)
                        result["registered"] = True
                    except (OSError, ValueError, RuntimeError) as e:
                        return {"success": False, "error": str(e), "result": result}
                
            else:
                return {"success": False, "error": f"Unknown tool: {tool_name}"}
        
        return {
            "success": True,
            "result": result,
            "features_used": {
                "shadow": arguments.get("shadow_enabled", False) if tool_name == "add_text" else False,
                "background": bool(arguments.get("background_color")) if tool_name == "add_text" else False,
                "multi_style": bool(arguments.get("text_styles")) if tool_name == "add_text" else False
            }
        }
        
    except Exception as e:
        print(f"[ERROR] Tool execution error: {e}", file=sys.stderr)
        print(f"[ERROR] Traceback: {traceback.format_exc()}", file=sys.stderr)
        return {"success": False, "error": str(e)}

def handle_request(request_data: str) -> Optional[str]:
    try:
        request = json.loads(request_data.strip())
        print(f"[DEBUG] Received request: {request.get('method', 'unknown')}", file=sys.stderr)
        
        if request.get("method") == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "experimental": {},
                        "tools": {"listChanged": False}
                    },
                    "serverInfo": {
                        "name": "capcut-mcp-unofficial",
                        "version": "0.1.0"
                    }
                }
            }
            return json.dumps(response)
            
        elif request.get("method") == "notifications/initialized":
            return None
            
        elif request.get("method") == "tools/list":
            response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {"tools": TOOLS}
            }
            return json.dumps(response)
            
        elif request.get("method") == "tools/call":
            tool_name = request["params"]["name"]
            arguments = request["params"].get("arguments", {})
            
            result = execute_tool(tool_name, arguments)
            
            response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "isError": not result["success"],
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, ensure_ascii=False, indent=2)
                        }
                    ]
                }
            }
            return json.dumps(response)
            
        else:
            error_response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "error": {"code": -32601, "message": "Method not found"}
            }
            return json.dumps(error_response)
            
    except Exception as e:
        print(f"[ERROR] Request handling error: {e}", file=sys.stderr)
        print(f"[ERROR] Traceback: {traceback.format_exc()}", file=sys.stderr)
        error_response = {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": 0, "message": str(e)}
        }
        return json.dumps(error_response)

def main():
    print("🚀 Starting CapCutMCP-unofficial...", file=sys.stderr)
    print(f"📋 Available tools: {len(TOOLS)} tools loaded", file=sys.stderr)
    print("CapCut Desktop draft tools", file=sys.stderr)
    print("🔌 Waiting for client connections...", file=sys.stderr)
    
    try:
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    print("[DEBUG] EOF received, shutting down", file=sys.stderr)
                    break
                
                response = handle_request(line)
                if response:
                    print(response)
                    sys.stdout.flush()
                    
            except EOFError:
                print("[DEBUG] EOF exception, shutting down", file=sys.stderr)
                break
            except Exception as e:
                print(f"[ERROR] Server error: {e}", file=sys.stderr)
                print(f"[ERROR] Traceback: {traceback.format_exc()}", file=sys.stderr)
                
    except KeyboardInterrupt:
        print("[INFO] Server stopped by user", file=sys.stderr)
    except Exception as e:
        print(f"[ERROR] Fatal server error: {e}", file=sys.stderr)
        print(f"[ERROR] Traceback: {traceback.format_exc()}", file=sys.stderr)

if __name__ == "__main__":
    main()
