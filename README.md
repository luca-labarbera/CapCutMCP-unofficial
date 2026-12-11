# CapCutMCP-unofficial

An unofficial MCP server for editing local CapCut Desktop projects on macOS. Give an agent a set of cuts and get a project you can keep editing in CapCut.

## What it adds

Compared with the documented [official CapCut plugin](https://www.capcut.com/tools/capcut-x-codex), this fork focuses on a local workflow:

- Create several named timelines in one CapCut Desktop project.
- Edit videos in place, including originals on an external SSD. `create_reels` never copies, uploads, or renders them.
- Check every cut before writing the project. Add editable titles and SRT cues, then inspect the saved draft for missing media.
- Use the local workflow without signing in to CapCut through the MCP server.

## Install

On a Mac with CapCut and the Codex CLI, run:

```bash
curl -fsSL https://raw.githubusercontent.com/luca-labarbera/CapCutMCP-unofficial/main/scripts/install.sh | bash
```

The installer sets up the server and the Italian skill in Codex. Open a new Codex chat after installing. If Python or FFmpeg is missing, the installer can install it with Homebrew.

**Prompt to send to an agent**

> Install [CapCutMCP-unofficial](https://github.com/luca-labarbera/CapCutMCP-unofficial) using the command in its README. Verify that Codex lists the MCP server and that `create_reels` is available. Use the included Italian skill when I ask for CapCut edits.

Then try: “Make a CapCut project with two timelines from this video. Use 12–20 seconds for the first and 34–45 seconds for the second. Reference the original file and register the project in CapCut.”

## Credits

Forked from [VectCutAPI](https://github.com/sun-guannan/VectCutAPI). Thanks to the VectCut contributors. Licensed under [Apache 2.0](LICENSE).
