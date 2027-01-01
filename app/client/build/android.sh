#!/usr/bin/env bash
# Build the Android app inside Docker, as you, with the SDK and caches in ~/.cache.
#   build/android.sh sdk       fetch the Android SDK and NDK once (accepts Google's SDK licence)
#   build/android.sh init      make the Android project in src-tauri/gen/android (done once; committed)
#   build/android.sh build     dist-android/: the release APK and AAB, and the private-network test APK
#   build/android.sh key       make the release signing key (once; keep it safe, see README)
#   build/android.sh shell CMD…
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cache=${XDG_CACHE_HOME:-$HOME/.cache}
keys=${GYAN_ANDROID_KEYS:-$HOME/.local/share/gyan-samvaad/android}
image=gyan-app-android-build
version=$(node -p "require('$here/src-tauri/tauri.conf.json').version" 2>/dev/null || grep -m1 '"version"' "$here/src-tauri/tauri.conf.json" | cut -d'"' -f4)
mkdir -p "$cache/android-sdk" "$cache/gradle" "$cache/cargo" "$cache/npm" "$cache/gyan-app-android-target" "$cache/gyan-app-home"

docker image inspect "$image" >/dev/null 2>&1 || docker build -f "$here/build/android.Dockerfile" -t "$image" "$here/build"

run() {
  local key_mount=()
  [ -f "$keys/keystore.properties" ] && key_mount=(-v "$keys:/keys:ro" -e GYAN_ANDROID_KEYSTORE=/keys/keystore.properties)
  docker run --rm --init --user "$(id -u):$(id -g)" \
    -e HOME=/cache/home -e CARGO_HOME=/cache/cargo -e CARGO_TARGET_DIR=/cache/target \
    -e npm_config_cache=/cache/npm ${DOCKER_ENV:-} \
    -v "$here:/src" -v "$cache/android-sdk:/cache/android-sdk" -v "$cache/gradle:/cache/gradle" \
    -v "$cache/cargo:/cache/cargo" -v "$cache/npm:/cache/npm" \
    -v "$cache/gyan-app-android-target:/cache/target" -v "$cache/gyan-app-home:/cache/home" \
    "${key_mount[@]}" "$image" "$@"
}

case "${1:-build}" in
  sdk)
    run bash -c 'yes | sdkmanager --sdk_root=$ANDROID_HOME --licenses >/dev/null
      sdkmanager --sdk_root=$ANDROID_HOME "cmdline-tools;latest" "platform-tools" "build-tools;37.0.0" \
        "platforms;android-37.0" "ndk;27.3.13750724"'
    ;;
  init)
    run bash -c 'npm ci --no-audit --no-fund && npx tauri android init --ci'
    ;;
  key)
    if [ -e "$keys/release.jks" ]; then echo "A key exists already: $keys/release.jks"; exit 1; fi
    mkdir -p "$keys" && chmod 700 "$keys"
    password=$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | head -c 28)
    docker run --rm --user "$(id -u):$(id -g)" -v "$keys:/keys" "$image" keytool -genkeypair -v \
      -keystore /keys/release.jks -alias gyan-samvaad -keyalg RSA -keysize 4096 -validity 10000 \
      -storepass "$password" -keypass "$password" -dname "CN=Gyan Samvaad" >/dev/null 2>&1
    printf 'storeFile=/keys/release.jks\nkeyAlias=gyan-samvaad\nstorePassword=%s\nkeyPassword=%s\n' "$password" "$password" > "$keys/keystore.properties"
    chmod 600 "$keys/release.jks" "$keys/keystore.properties"
    echo "Made $keys/release.jks and keystore.properties. Back both up somewhere safe."
    ;;
  shell)
    shift
    run "$@"
    ;;
  build)
    out="$here/dist-android"
    rm -rf "$out" && mkdir -p "$out"
    # The release: https only, signed with your key
    run bash -c 'npm ci --no-audit --no-fund && npx tauri android build --apk --aab --target aarch64 armv7'
    cp "$here"/src-tauri/gen/android/app/build/outputs/apk/universal/release/app-universal-release*.apk "$out/gyan-samvaad-$version.apk"
    cp "$here"/src-tauri/gen/android/app/build/outputs/bundle/universalRelease/app-universal-release.aab "$out/gyan-samvaad-$version.aab"
    # The test: also plain http to a private network; its own app ID, so it installs beside the release
    DOCKER_ENV="-e VITE_LAN_TEST=1" run bash -c 'npx tauri android build --apk --target aarch64 armv7 --config src-tauri/tauri.lan-test.conf.json'
    cp "$here"/src-tauri/gen/android/app/build/outputs/apk/universal/release/app-universal-release*.apk "$out/gyan-samvaad-$version-lan-test.apk"
    ls -l "$out"
    ;;
esac
