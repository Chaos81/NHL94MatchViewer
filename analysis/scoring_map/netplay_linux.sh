#!/usr/bin/env bash
# The netplay bot's host on Linux (x86_64): RetroArch 1.17.0, Genesis Plus GX built for cross-platform netplay, a
# silent sound device, and bot_net.py serving. Tested 2026-12-16 in WSL Ubuntu 24.04 against a Windows player.
#
#   netplay_linux.sh setup DIR          download RetroArch 1.17.0, build the core, write DIR/ra/retroarch.cfg
#   netplay_linux.sh bundle DIR OUT.tar.gz   DIR's RetroArch and core with the bot's code: all a cloud host needs
#   netplay_linux.sh serve DIR ROM [VERSION]   start the sound device, then bot_net.py serve (it starts RetroArch);
#       from a bundle unpacked at DIR, DIR/repo/analysis/scoring_map/netplay_linux.sh serve DIR ROM
#   Environment: NHL94_NET_PORT (55435), NHL94_NET_PASSWORD (a session's netplay password; none if unset),
#   NHL94_NET_SYSTEM (genesis or snes: Genesis Plus GX and GENS Bot, or Snes9x and SNES Bot),
#   NHL94_NET_LEVEL (the bot's difficulty, 0 to 100; 100 if unset: bot_level.py),
#   NHL94_NET_ROMS (a JSON file of the ROMs the person may switch to by netplay chat: bot_net.py load_roms),
#   NHL94_NET_PRACTICE (1: on the Genesis the person holds A to save a moment and taps A to go back to it).
#
# Why each piece (BOT_PLAN "Playing the bot online", STUDY_NOTES "Netplay rewinds"):
# - Genesis Plus GX declares its save states platform-dependent (RETRO_SERIALIZATION_QUIRK_PLATFORM_DEPENDENT), and
#   RetroArch then refuses netplay between Windows and Linux ("This core does not support netplay between different
#   platforms"). The community's core (nhl94online.com) allows it; the same core with that one flag cleared connected
#   to the user's and played without a desync. Built from v1.7.4 ed5c591, the user's version.
# - Paced at 60.4 frames a second by its sound (a PulseAudio null sink): just above players' 60 Hz monitors, so the
#   host stays ahead and the bot's inputs reach the player before they are needed.
# - Not announced, not relayed, keyboard and joypad off; the netplay port is the only one to open to the player.
# - bot_net.py starts RetroArch itself: Linux lets a program read only its own children's memory (Yama).
set -euo pipefail
trap 'echo "netplay_linux.sh: failed at line $LINENO" >&2' ERR

RA_URL="https://buildbot.libretro.com/stable/1.17.0/linux/x86_64/RetroArch.7z"
CORE_REPO="https://github.com/libretro/Genesis-Plus-GX.git"
CORE_COMMIT="ed5c591"
SNES_REPO="https://github.com/libretro/snes9x.git"
SNES_COMMIT="c557884"                              # the user's Snes9x 1.60: no platform-dependent states, no patch
PORT="${NHL94_NET_PORT:-55435}"
HERE="$(cd "$(dirname "$0")" && pwd)"

write_cfg() {
    local dir="$1"
    case "${NHL94_NET_PASSWORD:-}" in
        *'"'*|*'\'*) echo "NHL94_NET_PASSWORD may not hold a double quote or a backslash (retroarch.cfg)" >&2; exit 1 ;;
    esac
    cat > "$dir/ra/retroarch.cfg" <<EOF
video_driver = "null"
menu_driver = "null"
input_driver = "null"
input_joypad_driver = "null"
audio_driver = "pulse"
audio_enable = "true"
audio_sync = "true"
audio_mute_enable = "true"
audio_volume = "-80.000000"
audio_rate_control = "true"
audio_max_timing_skew = "0.050000"
video_refresh_rate = "60.400000"
video_vsync = "false"
vrr_runloop_enable = "false"
libretro_directory = "$dir/ra/cores"
libretro_info_path = "$dir/ra/info"
savestate_directory = "$dir/ra/states"
savestate_auto_index = "false"
log_to_file = "true"
log_dir = "$dir/ra/logs"
log_to_file_timestamp = "false"
log_verbosity = "true"
config_save_on_exit = "false"
pause_nonactive = "false"
netplay_public_announce = "false"
netplay_use_mitm_server = "false"
netplay_nat_traversal = "false"
netplay_ip_port = "$PORT"
netplay_nickname = "NHL94 Bot"
netplay_password = "${NHL94_NET_PASSWORD:-}"
netplay_spectate_password = "${NHL94_NET_PASSWORD:-}"
netplay_input_latency_frames_min = "0"
netplay_input_latency_frames_range = "0"
network_cmd_enable = "true"
network_cmd_port = "55365"
network_remote_enable = "true"
network_remote_base_port = "55410"
network_remote_enable_user_p1 = "true"
cheevos_enable = "false"
EOF
}

setup() {
    local dir="$1"
    mkdir -p "$dir/ra/cores" "$dir/ra/info" "$dir/ra/logs" "$dir/pulse"
    cd "$dir"
    echo "== RetroArch 1.17.0"
    [ -f RetroArch.7z ] || curl -sSfL -o RetroArch.7z "$RA_URL"
    7z x -y RetroArch.7z "RetroArch-Linux-x86_64/RetroArch-Linux-x86_64.AppImage" > /dev/null
    (cd RetroArch-Linux-x86_64 && chmod +x RetroArch-Linux-x86_64.AppImage &&
        ./RetroArch-Linux-x86_64.AppImage --appimage-extract > /dev/null)
    echo "== Genesis Plus GX $CORE_COMMIT, cross-platform netplay"
    [ -d Genesis-Plus-GX ] || git clone -q "$CORE_REPO"
    (cd Genesis-Plus-GX && git checkout -q "$CORE_COMMIT" && git checkout -q -- libretro/libretro.c &&
        sed -i 's/uint64_t serialization_quirks = RETRO_SERIALIZATION_QUIRK_PLATFORM_DEPENDENT;/uint64_t serialization_quirks = 0;/' libretro/libretro.c &&
        grep -q "serialization_quirks = 0;" libretro/libretro.c &&
        make -f Makefile.libretro -j"$(nproc)" > "$dir/core_build.log" 2>&1)
    cp Genesis-Plus-GX/genesis_plus_gx_libretro.so ra/cores/
    echo "== Snes9x $SNES_COMMIT"
    [ -d snes9x ] || git clone -q "$SNES_REPO"
    (cd snes9x && git checkout -q "$SNES_COMMIT" && cd libretro && make -j"$(nproc)" > "$dir/snes_build.log" 2>&1)
    cp snes9x/libretro/snes9x_libretro.so ra/cores/
    cat > ra/info/snes9x_libretro.info <<'EOF'
display_name = "Nintendo - SNES / SFC (Snes9x - Current)"
corename = "Snes9x"
display_version = "1.60"
savestate = "true"
savestate_features = "deterministic"
supported_extensions = "smc|sfc|swc|fig|bs|st"
EOF
    cat > ra/info/genesis_plus_gx_libretro.info <<'EOF'
display_name = "Sega - MS/GG/MD/CD (Genesis Plus GX)"
corename = "Genesis Plus GX"
display_version = "v1.7.4"
savestate = "true"
savestate_features = "deterministic"
supported_extensions = "mdx|md|smd|gen|bin|cue|iso|chd|bms|sms|gg|sg|68k|sgd|m3u"
EOF
    write_cfg "$dir"
    echo "ready: $dir"
}

bundle() {
    # packed straight from where the files are (nothing copied or deleted); the repo's commit beside OUT
    # (retroarch_client: a test's second copy of RetroArch, not for the host)
    local dir="$1" out="$2" repo
    repo="$(cd "$HERE/../.." && pwd)"
    local bot=()
    for f in bot.py bot_level.py bot_live.py bot_net.py netplay_linux.sh gen_play_frames.json gen_ot_passes.json gen_ea_frames.json \
            snes_bot.py snes_view.py snes_bot_live.py snes_deke_templates.json snes_play_frames.json snes_ot_passes.json \
            snes_plays.json; do
        bot+=("analysis/scoring_map/$f")
    done
    tar -czf "$out" --exclude=retroarch_client \
        -C "$dir" RetroArch-Linux-x86_64/squashfs-root ra/cores/genesis_plus_gx_libretro.so \
            ra/info/genesis_plus_gx_libretro.info ra/cores/snes9x_libretro.so ra/info/snes9x_libretro.info \
        -C "$repo" --transform 's,^analysis/,repo/analysis/,;s,^tools/,repo/tools/,' "${bot[@]}" \
            $(cd "$repo" && ls tools/systems/*.py)
    git -C "$repo" rev-parse --short HEAD > "$out.commit" 2>/dev/null || true
    echo "bundle: $out ($(du -h "$out" | cut -f1)), commit $(cat "$out.commit" 2>/dev/null)"
}

serve() {
    local dir="$1" rom="$2" version="${3:-}"
    local core="$dir/ra/cores/genesis_plus_gx_libretro.so"
    case "${NHL94_NET_SYSTEM:-genesis}" in
        genesis) ;;
        snes) core="$dir/ra/cores/snes9x_libretro.so" ;;
        *) echo "netplay_linux.sh: unknown NHL94_NET_SYSTEM=$NHL94_NET_SYSTEM" >&2; exit 2 ;;
    esac
    mkdir -p "$dir/ra/logs" "$dir/ra/states" "$dir/pulse"
    write_cfg "$dir"
    unset PULSE_SERVER DISPLAY WAYLAND_DISPLAY
    export PULSE_RUNTIME_PATH="$dir/pulse"
    pactl info > /dev/null 2>&1 ||
        pulseaudio --start --exit-idle-time=-1 -n --load="module-null-sink sink_name=silent" \
            --load=module-native-protocol-unix
    exec python3 -u "$HERE/bot_net.py" serve "$dir/ra" \
        "$dir/RetroArch-Linux-x86_64/squashfs-root/usr/bin/retroarch" \
        "$core" "$rom" ${version:+"$version"}
}

case "${1:-}" in
    setup) setup "$(realpath -m "$2")" ;;
    bundle) bundle "$(realpath "$2")" "$(realpath -m "$3")" ;;
    serve) serve "$(realpath -m "$2")" "$(realpath "$3")" "${4:-}" ;;
    *) sed -n '2,14p' "$0"; exit 1 ;;
esac
