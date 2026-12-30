#!/usr/bin/env bash
set -euo pipefail

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Error: Not inside a Git repository."
  exit 1
fi

REPO_ROOT=$(git rev-parse --show-toplevel)
cd "$REPO_ROOT"

PROJECT_NAME=$(basename "$REPO_ROOT")
BRANCH=$(git branch --show-current)
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
OUT_DIR="$REPO_ROOT/dist"
ZIP_PATH="$OUT_DIR/${PROJECT_NAME}_${TIMESTAMP}.zip"

if find . -maxdepth 3 -name ".env*" ! -name "*.example" | grep -q .; then
  echo "WARNING: Found .env file(s). They will be excluded from the zip, but double-check git status."
fi

COMMIT_MSG="${1:-Update $PROJECT_NAME ($TIMESTAMP)}"

git add -A
if ! git diff --cached --quiet; then
  git commit -m "$COMMIT_MSG"
  git push origin "$BRANCH"
  echo "Pushed commit to origin/$BRANCH."
else
  echo "No uncommitted changes; skipping commit/push."
fi

mkdir -p "$OUT_DIR"

zip -r "$ZIP_PATH" . \
  -x "*.git*" \
  -x "*.env*" \
  -x "*__pycache__*" \
  -x "*.DS_Store" \
  -x "*node_modules*" \
  -x "*venv*" \
  -x "*.venv*" \
  -x "dist/*" >/dev/null

echo "Created clean archive: $ZIP_PATH"
