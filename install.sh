#!/usr/bin/env bash
# install.sh — copy the four skills into the skills directory of the agents you use.
#   bash install.sh              # auto-detect: ~/.claude/skills and ~/.codex/skills if they exist
#   bash install.sh --dir ~/.config/my-agent/skills
#   bash install.sh --link       # symlink instead of copy (keeps the repo as the source of truth)
# The scripts are also usable standalone: python3 scripts/<tool>.py --help
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
MODE="copy"
TARGET=""
while [ $# -gt 0 ]; do
  case "$1" in
    --link) MODE="link"; shift ;;
    --dir) TARGET="$2"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
if [ -z "$TARGET" ]; then
  for d in "$HOME/.claude/skills" "$HOME/.codex/skills" "$HOME/.config/opencode/skills"; do
    [ -d "$d" ] && TARGET="$TARGET $d"
  done
fi
if [ -z "${TARGET// /}" ]; then
  mkdir -p "$HOME/.claude/skills"; TARGET="$HOME/.claude/skills"
fi
for dest in $TARGET; do
  mkdir -p "$dest"
  for s in video-director video-sourcing video-editing video-styles; do
    rm -rf "${dest:?}/$s"
    if [ "$MODE" = "link" ]; then ln -s "$REPO/skills/$s" "$dest/$s"; else cp -R "$REPO/skills/$s" "$dest/$s"; fi
    echo "  $MODE $s -> $dest/$s"
  done
  cp -R "$REPO/scripts" "$dest/video-editor-scripts" 2>/dev/null || true
done
echo "installed. check the environment with: python3 $REPO/scripts/doctor.py"
