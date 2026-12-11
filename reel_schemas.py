def object_schema(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required),
            "additionalProperties": False}


_PATH = {"type": "string", "minLength": 1}
_TIME = {"type": "number", "minimum": 0}
_RANGE = {"start": _TIME, "end": _TIME}
_CLIP = object_schema({"path": {**_PATH, "description": "Absolute path to the original local video."},
                       **_RANGE}, ("path", "start", "end"))
_TITLE = object_schema({"text": _PATH, **_RANGE}, ("text", "start", "end"))
_REEL = object_schema({
    "name": _PATH,
    "clips": {"type": "array", "minItems": 1, "items": _CLIP,
              "description": "Source ranges in seconds. Clips play back to back in this order."},
    "title": {**_TITLE, "description": "Optional on-screen title. Times refer to the assembled reel."},
    "srt_path": {**_PATH, "description": "Optional absolute path to an SRT timed to the assembled reel."},
}, ("name", "clips"))

REEL_TOOLS = [
    {"name": "create_reels",
     "description": "Build an editable CapCut Desktop project with one named timeline per reel. "
                    "References original local videos in place, without copying, uploading or rendering them.",
     "inputSchema": object_schema({
         "project_name": _PATH,
         "reels": {"type": "array", "items": _REEL, "minItems": 1},
         "output_folder": {**_PATH, "description": "Existing parent directory for a standalone draft."},
         "register_in_capcut": {"type": "boolean", "default": False,
                                "description": "Create the draft directly in the macOS CapCut Desktop library."},
         "width": {"type": "integer", "minimum": 1, "default": 1080},
         "height": {"type": "integer", "minimum": 1, "default": 1920},
         "validate_only": {"type": "boolean", "default": False,
                           "description": "Check source files, times and overlays, and report the cuts. Write nothing."},
     }, ("project_name", "reels"))},
    {"name": "inspect_draft",
     "description": "Report timeline names, durations, track counts and missing local media in a saved CapCut draft.",
     "inputSchema": object_schema({"draft_path": _PATH}, ("draft_path",))},
]
