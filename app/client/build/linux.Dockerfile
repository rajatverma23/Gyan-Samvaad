# Builds the app for Linux, and runs it for the end-to-end test. Nothing is installed on the machine.
FROM rust:1.101.0-bookworm

# What Tauri needs on Linux, and for the test: a screen without a monitor, the WebKit driver,
# the GStreamer parts WebKit records and plays sound with, and a sound server with no speakers
RUN apt-get update && apt-get install -y --no-install-recommends \
      libwebkit2gtk-4.1-dev libxdo-dev libssl-dev libayatana-appindicator3-dev librsvg2-dev patchelf file \
      xvfb xauth dbus-x11 webkit2gtk-driver librsvg2-bin \
      gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-pulseaudio \
      pulseaudio fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

# Node 22 for the screens
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# Drives the built app in the test
RUN cargo install tauri-driver --version 2.2.0 --locked && rm -rf /usr/local/cargo/registry

WORKDIR /src
