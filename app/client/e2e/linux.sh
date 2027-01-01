#!/usr/bin/env bash
# The end-to-end test of the built Linux app, in the build image: a screen without a monitor,
# a sound server without speakers, WebKit's made-up microphone, and WebDriver.
#   SERVER=http://127.0.0.1:8110 e2e/linux.sh     (the app server must be running there)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
# The image has no entry for your user, which the sound server and dbus need: give it one
users=$(mktemp)
trap 'rm -f "$users"' EXIT
docker run --rm gyan-app-linux-build cat /etc/passwd > "$users"
echo "tester:x:$(id -u):$(id -g)::/cache/home:/bin/bash" >> "$users"
chmod 644 "$users"
export DOCKER_MOUNTS="-v $users:/etc/passwd:ro"
DOCKER_ENV="-e SERVER=${SERVER:-http://127.0.0.1:8110} -e GYAN_APP_FAKE_MIC=1" \
  "$here/build/linux.sh" shell bash -c '
    set -e
    rm -rf "$HOME/.local/share/io.github.rajatverma23.gyansamvaad"   # a first start every time
    export XDG_RUNTIME_DIR=$(mktemp -d)
    Xvfb :99 -screen 0 1280x900x24 -nolisten tcp & export DISPLAY=:99
    eval "$(dbus-launch --sh-syntax)"
    pulseaudio --daemonize=yes --exit-idle-time=-1 --disallow-exit -n \
      --load=module-null-sink --load=module-native-protocol-unix >/dev/null 2>&1 || true
    sleep 1
    tauri-driver --port 4444 >/tmp/driver.log 2>&1 &
    sleep 2
    node e2e/linux.mjs
  '
