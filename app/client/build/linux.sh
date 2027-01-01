#!/usr/bin/env bash
# Build the Linux app (.deb and AppImage) inside Docker, as you, with the caches in ~/.cache.
#   build/linux.sh              build; the packages land in dist-linux/
#   build/linux.sh icons        make src-tauri/icons from icon.svg
#   build/linux.sh shell CMD…   run a command in the build image (used by the end-to-end test)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cache=${XDG_CACHE_HOME:-$HOME/.cache}
image=gyan-app-linux-build
mkdir -p "$cache/cargo" "$cache/npm" "$cache/gyan-app-target" "$cache/gyan-app-home"

docker image inspect "$image" >/dev/null 2>&1 || docker build -f "$here/build/linux.Dockerfile" -t "$image" "$here/build"

run() {
  docker run --rm --init --user "$(id -u):$(id -g)" --network host \
    -e HOME=/cache/home -e CARGO_HOME=/cache/cargo -e CARGO_TARGET_DIR=/cache/target \
    -e npm_config_cache=/cache/npm -e APPIMAGE_EXTRACT_AND_RUN=1 -e NO_STRIP=1 \
    ${DOCKER_ENV:-} \
    -v "$here:/src" -v "$cache/cargo:/cache/cargo" -v "$cache/npm:/cache/npm" \
    -v "$cache/gyan-app-target:/cache/target" -v "$cache/gyan-app-home:/cache/home" \
    ${DOCKER_MOUNTS:-} \
    "$image" "$@"
}

case "${1:-build}" in
  icons)
    run bash -c 'rsvg-convert -w 1024 -h 1024 icon.svg -o /tmp/icon.png && npx tauri icon /tmp/icon.png -o src-tauri/icons'
    ;;
  shell)
    shift
    run "$@"
    ;;
  build)
    run bash -c 'npm ci --no-audit --no-fund && npx tauri build --bundles deb,appimage'
    rm -rf "$here/dist-linux" && mkdir -p "$here/dist-linux"
    cp "$cache"/gyan-app-target/release/bundle/deb/*.deb "$cache"/gyan-app-target/release/bundle/appimage/*.AppImage "$here/dist-linux/"
    ls -l "$here/dist-linux"
    ;;
esac
