#!/usr/bin/env bash
# At the start of each session: make sure the tools' Python is ready, then
# tell Claude where the user's jobs folder stands, so it can welcome a new
# user or open with a short briefing. Reads local files only. What it
# prints becomes part of the conversation, so it goes to Anthropic with it.
ROOT="${CLAUDE_PLUGIN_ROOT:-}"
[ -n "$ROOT" ] || exit 0
FOLDER="${CLAUDE_PROJECT_DIR:-$PWD}"
if ! PROBLEM="$("$ROOT/hooks/setup_python.sh")"; then
  # The reasons are fixed sentences in setup_python.sh, so they are safe inside JSON.
  if [ -f "$FOLDER/profile.yaml" ] || [ -f "$FOLDER/projects.yaml" ]; then
    WHEN="Tell the user in your first reply, in plain words."
  else
    WHEN="Only mention it if the user asks for something from the Builder's Brain."
  fi
  printf '{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s"}}\n' \
    "The Australian Builder's Brain can't fill documents or work out money yet. $PROBLEM $WHEN Until it's fixed, answer from the pages in its brain folder, and never do its money sums yourself."
  exit 0
fi
PY="${CLAUDE_PLUGIN_DATA:-}/venv/bin/python"
[ -x "$PY" ] || PY="python3"
"$PY" "$ROOT/tools/start.py" brief "$FOLDER" --hook 2>/dev/null || true
exit 0
