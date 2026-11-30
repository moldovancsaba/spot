#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$PROJECT_DIR/../.." && pwd)"
APP_NAME="spot"
BUILD_DIR="$PROJECT_DIR/.build/debug"
BUNDLE_DIR="$PROJECT_DIR/dist"
APP_BUNDLE="$BUNDLE_DIR/$APP_NAME.app"
CORE_DIR_NAME="spot-core"
ICON_BUILD_DIR="$PROJECT_DIR/.build/icon-assets"
ICON_PATH="$ICON_BUILD_DIR/spot.icns"
LAUNCHER_PATH="$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/bin/launch-bundled-appliance.sh"

cd "$PROJECT_DIR"
swift build
bash "$PROJECT_DIR/build-icon.sh" >/dev/null

rm -rf "$APP_BUNDLE" "$BUNDLE_DIR/Spot.app"
mkdir -p \
  "$APP_BUNDLE/Contents/MacOS" \
  "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/bin" \
  "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/backend" \
  "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/src" \
  "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/ssot"

cp "$BUILD_DIR/$APP_NAME" "$APP_BUNDLE/Contents/MacOS/$APP_NAME"
chmod +x "$APP_BUNDLE/Contents/MacOS/$APP_NAME"

rsync -a --delete \
  --exclude "__pycache__/" \
  --exclude ".pytest_cache/" \
  --exclude ".ruff_cache/" \
  "$REPO_ROOT/backend/" "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/backend/"
rsync -a --delete \
  --exclude "__pycache__/" \
  --exclude ".pytest_cache/" \
  --exclude ".ruff_cache/" \
  "$REPO_ROOT/src/" "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/src/"
rsync -a --delete \
  --exclude ".DS_Store" \
  "$REPO_ROOT/ssot/" "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/ssot/"
cp "$REPO_ROOT/requirements.txt" "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/requirements.txt"
if [[ -d "$REPO_ROOT/models" ]]; then
  rsync -a --delete "$REPO_ROOT/models/" "$APP_BUNDLE/Contents/Resources/$CORE_DIR_NAME/models/"
fi

cat > "$LAUNCHER_PATH" <<'EOF'
#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CORE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG_DIR="${HOME}/Library/Application Support/spot"
CONFIG_FILE="$CONFIG_DIR/native-runtime.env"
RUNS_DIR_DEFAULT="$CONFIG_DIR/runs"
LOGS_DIR_DEFAULT="${HOME}/Library/Logs/spot"
SSOT_PATH="$CORE_ROOT/ssot/ssot.json"
PORT="${SPOT_NATIVE_PORT:-8765}"

mkdir -p "$CONFIG_DIR" "$RUNS_DIR_DEFAULT" "$LOGS_DIR_DEFAULT"

if [[ -f "$CONFIG_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$CONFIG_FILE"
fi

# Readable process names: prefer the renamed runtime copy inside the project venv; it resolves the
# venv through the adjacent pyvenv.cfg, so the backend and every worker it spawns show up in the
# process list as "spot-python" instead of a bare python path. Falls back to the configured python.
NAMED_PYTHON="/Users/Shared/Projects/spot/.venv/bin/spot-python"
if [[ -x "$NAMED_PYTHON" ]]; then
  PYTHON_BIN="$NAMED_PYTHON"
else
  PYTHON_BIN="${SPOT_NATIVE_PYTHON_BIN:-}"
fi
if [[ -z "$PYTHON_BIN" || ! -x "$PYTHON_BIN" ]]; then
  echo "Missing executable SPOT_NATIVE_PYTHON_BIN. Configure $CONFIG_FILE first." >&2
  exit 1
fi

RUNS_DIR="${SPOT_NATIVE_RUNS_DIR:-$RUNS_DIR_DEFAULT}"
LOGS_DIR="${SPOT_NATIVE_LOGS_DIR:-$LOGS_DIR_DEFAULT}"
MODELS_HOME="${SPOT_MODELS_HOME:-/Users/Shared/Models}"
HF_HOME="${SPOT_HF_HOME:-$MODELS_HOME/huggingface}"
HF_HUB_CACHE="${SPOT_HF_HUB_CACHE:-$HF_HOME/hub}"
OLLAMA_MODELS="${SPOT_OLLAMA_MODELS:-$MODELS_HOME}"
MLX_MODELS_DIR="${SPOT_MLX_MODELS_DIR:-$MODELS_HOME/mlx-local}"
AUTH_ENABLED="${SPOT_AUTH_ENABLED:-1}"
ACCESS_CODE="${SPOT_LOCAL_ACCESS_CODE:-}"
LOCKED_SSOT_PATH="${SPOT_LOCKED_SSOT_PATH:-$SSOT_PATH}"
PRODUCTION_MODE="${SPOT_PRODUCTION_MODE:-1}"
# Review routing. {spot} exists to put suspected antisemitic rows in front of a human, but a queue equal to
# the whole corpus is unusable, so the default clears rows with nothing suspicious about them and routes a
# deterministic audit sample of cleared rows to review, keeping the miss rate measurable.
#   SPOT_REVIEW_POLICY: all | certificate | suspicious | trinity   (SPOT_DISABLE_AUTO_CLEAR=1 forces "all")
SPOT_REVIEW_POLICY="${SPOT_REVIEW_POLICY:-trinity}"
SPOT_AUDIT_SAMPLE_PCT="${SPOT_AUDIT_SAMPLE_PCT:-10}"
RESIDENT_LANES="${SPOT_OLLAMA_KEEP_ALIVE_MODELS:-gemma2:2b=8760h,qwen2.5:7b=5m,llama3.1:8b=5m}"
TERTIARY_MODEL="${SPOT_ROUTE_CLASSIFIER_TERTIARY_MODEL:-gemma2:2b}"
JEV_SOLO_THRESHOLD="${SPOT_JEV_SOLO_THRESHOLD:-0.95}"
PHASED_BATCHES="${SPOT_PHASED_BATCHES:-1}"
PRIMARY_SERVICE_URL="${SPOT_PRIMARY_SERVICE_URL:-http://127.0.0.1:8771}"
SPOT_PARALLEL_WORKERS="${SPOT_PARALLEL_WORKERS:-2}"
JEV_URL="${SPOT_JEV_URL:-http://127.0.0.1:8770}"
DEFAULT_CALIBRATION="$CORE_ROOT/models/calibration/calibration-v1.json"
CALIBRATION_PATH="${SPOT_CALIBRATION_PATH:-$DEFAULT_CALIBRATION}"
# Tuned adapter produced by the learning pipeline; empty disables it.
DEFAULT_ADAPTER="/Users/Shared/Models/spot-adapters/schema-20261112"
MLX_ADAPTER_PATH="${SPOT_MLX_ADAPTER_PATH:-$DEFAULT_ADAPTER}"

mkdir -p "$RUNS_DIR" "$LOGS_DIR" "$MODELS_HOME" "$HF_HOME" "$HF_HUB_CACHE" "$OLLAMA_MODELS" "$MLX_MODELS_DIR" "$MODELS_HOME/manifest"
cd "$CORE_ROOT"

if [[ "${SPOT_RUN_PREFLIGHT:-1}" == "1" ]]; then
  "$PYTHON_BIN" -m src.cli preflight \
    --ssot "$LOCKED_SSOT_PATH" \
    --runs-dir "$RUNS_DIR" \
    --port "$PORT"
fi

export RUNS_DIR="$RUNS_DIR"
export SPOT_MODELS_HOME="$MODELS_HOME"
export SPOT_HF_HOME="$HF_HOME"
export SPOT_HF_HUB_CACHE="$HF_HUB_CACHE"
export SPOT_OLLAMA_MODELS="$OLLAMA_MODELS"
export SPOT_MLX_MODELS_DIR="$MLX_MODELS_DIR"
export HF_HOME="$HF_HOME"
export HUGGINGFACE_HUB_CACHE="$HF_HUB_CACHE"
export HF_HUB_CACHE="$HF_HUB_CACHE"
export OLLAMA_MODELS="$OLLAMA_MODELS"
export SPOT_AUTH_ENABLED="$AUTH_ENABLED"
export SPOT_PRODUCTION_MODE="$PRODUCTION_MODE"
export SPOT_LOCKED_SSOT_PATH="$LOCKED_SSOT_PATH"
export SPOT_REVIEW_POLICY="$SPOT_REVIEW_POLICY"
export SPOT_AUDIT_SAMPLE_PCT="$SPOT_AUDIT_SAMPLE_PCT"
export SPOT_OLLAMA_KEEP_ALIVE_MODELS="$RESIDENT_LANES"
export SPOT_ROUTE_CLASSIFIER_TERTIARY_MODEL="$TERTIARY_MODEL"
export SPOT_JEV_SOLO_THRESHOLD="$JEV_SOLO_THRESHOLD"
export SPOT_PHASED_BATCHES="$PHASED_BATCHES"
export SPOT_PRIMARY_SERVICE_URL="$PRIMARY_SERVICE_URL"
export SPOT_PARALLEL_WORKERS="$SPOT_PARALLEL_WORKERS"
export SPOT_JEV_URL="$JEV_URL"
if [[ -f "$CALIBRATION_PATH" ]]; then
  export SPOT_CALIBRATION_PATH="$CALIBRATION_PATH"
fi
if [[ -d "$MLX_ADAPTER_PATH" ]]; then
  export SPOT_MLX_ADAPTER_PATH="$MLX_ADAPTER_PATH"
fi
if [[ -n "$ACCESS_CODE" ]]; then
  export SPOT_LOCAL_ACCESS_CODE="$ACCESS_CODE"
fi

# The backend spawns segment workers with SPOT_NATIVE_PYTHON_BIN; export the named runtime so every
# worker inherits the readable process name instead of a bare python path.
export SPOT_NATIVE_PYTHON_BIN="$PYTHON_BIN"
exec "$PYTHON_BIN" -m uvicorn backend.main:app --host 127.0.0.1 --port "$PORT"
EOF
chmod +x "$LAUNCHER_PATH"

cp "$PROJECT_DIR/Info.plist" "$APP_BUNDLE/Contents/Info.plist"
cp "$ICON_PATH" "$APP_BUNDLE/Contents/Resources/spot.icns"
echo -n "APPL????" > "$APP_BUNDLE/Contents/PkgInfo"

codesign --force --deep --sign - "$APP_BUNDLE" >/dev/null 2>&1 || true

echo "$APP_BUNDLE"
