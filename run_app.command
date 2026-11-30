#!/usr/bin/env bash
# DATA-SCOPE launcher for macOS: double-click in Finder.
# (First time: right-click > Open, because the file is not signed.)
cd "$(dirname "$0")" && exec ./run_app.sh
