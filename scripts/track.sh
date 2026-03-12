#!/bin/bash
# OpenSpec Tracker - Bash wrapper for Unix/macOS
# Usage: ./track.sh [-p <path>] [-f <ascii|markdown|json|html>] [-s <file>]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/main.py"

# Find Python
PYTHON="python3"
if command -v python3 &> /dev/null; then
    PYTHON="python3"
elif command -v python &> /dev/null; then
    PYTHON="python"
else
    echo "Python interpreter not found. Please install Python 3.x." >&2
    exit 1
fi

# Parse arguments
TARGET_PATH="."
FORMAT="html"
SAVE=""

while getopts "p:f:s:h" opt; do
    case $opt in
        p) TARGET_PATH="$OPTARG" ;;
        f) FORMAT="$OPTARG" ;;
        s) SAVE="$OPTARG" ;;
        h)
            echo "Usage: $0 [-p <path>] [-f <format>] [-s <file>]"
            echo "  -p  Path to OpenSpec project (default: current directory)"
            echo "  -f  Output format: ascii, markdown, json, html (default: html)"
            echo "  -s  Save output to file"
            exit 0
            ;;
        \?)
            echo "Invalid option: -$OPTARG" >&2
            exit 1
            ;;
    esac
done

# Build arguments
ARGS=("--path" "$TARGET_PATH" "--format" "$FORMAT")
if [ -n "$SAVE" ]; then
    ARGS+=("--save" "$SAVE")
fi

# Run Python script
"$PYTHON" "$PYTHON_SCRIPT" "${ARGS[@]}"
