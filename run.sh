#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ACTIVE_VERSION="v2"
if [ -f "${SCRIPT_DIR}/.version" ]; then
    ACTIVE_VERSION="$(cat "${SCRIPT_DIR}/.version" | tr -d '[:space:]')"
fi

# Check if user specifically passed --v1 or --v2 as argument to run.sh
RUN_MODE="$ACTIVE_VERSION"
FILTERED_ARGS=()
for arg in "$@"; do
    if [ "$arg" = "--v1" ]; then
        RUN_MODE="v1"
    elif [ "$arg" = "--v2" ]; then
        RUN_MODE="v2"
    else
        FILTERED_ARGS+=("$arg")
    fi
done

if [ "$RUN_MODE" = "v1" ]; then
    echo "Starting Pantry Assistant (Version 1.0 - Classic tested baseline)..."
    cd "${SCRIPT_DIR}/src/v1"
    python3 main.py "${FILTERED_ARGS[@]}"
else
    echo "Starting Pantry Assistant (Version 2.0 - Open Food Facts + ML + OCR)..."
    cd "${SCRIPT_DIR}/src"
    python3 main.py "${FILTERED_ARGS[@]}"
fi
