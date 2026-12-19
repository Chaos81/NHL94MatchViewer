#!/bin/bash
# The helper in its stream mode on a Mac: live stats for OBS as well (http://localhost:9494/overlay.html).
exec "$(dirname "$0")/NHL94 Helper.command" --live-local
