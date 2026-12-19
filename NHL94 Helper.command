#!/bin/bash
# Starts the NHL '94 Helper on a Mac (double-click it): records games played in Port Two (its Options >
# Companion apps turned on) and lists them at http://localhost:9494/. Games are kept in Documents/NHL94 Viewer.
# Needs Python 3. Close the window to stop it.
cd "$(dirname "$0")" || exit 1
export NHL94_HOME="$HOME/Documents/NHL94 Viewer"
mkdir -p "$NHL94_HOME"
if [ ! -f rink_gens.js ] || [ ! -f rink_snes.js ]; then
  python3 tools/embed_rink.py || echo "(The rink pictures could not be embedded: clips can't be saved. It needs: python3 -m pip install pillow)"
fi
cp viewer.html season.html helper.html overlay.html rink_* "$NHL94_HOME/"
exec python3 tools/nhl94_helper.py "$@"
