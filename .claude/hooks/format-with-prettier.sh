#!/usr/bin/env bash
# PostToolUse hook (Edit|Write): format the edited file with the client's local prettier.
# Claude Code passes the hook payload as JSON on stdin; the path is at .tool_input.file_path.
# Always exits 0 so a formatting problem never blocks Claude.

INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
[ -z "$FILE" ] && exit 0

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
CLIENT_DIR="$PROJECT_DIR/client"

# Only files under client/, never node_modules
case "$FILE" in
  "$CLIENT_DIR"/*) ;;
  *) exit 0 ;;
esac
case "$FILE" in
  */node_modules/*) exit 0 ;;
esac

# Only supported extensions
case "$FILE" in
  *.js|*.ts|*.vue|*.css|*.json|*.html|*.md) ;;
  *) exit 0 ;;
esac

[ -f "$FILE" ] || exit 0

cd "$CLIENT_DIR" && npx --no-install prettier --write "$FILE" >/dev/null 2>&1
exit 0
