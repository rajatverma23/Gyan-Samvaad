# Builds the Android app. The Android SDK and NDK are not in the image: build/android.sh fetches
# them once into ~/.cache/android-sdk, which is mounted at /cache/android-sdk.
FROM rust:1.101.0-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jdk-headless unzip \
    && rm -rf /var/lib/apt/lists/*

# Node 22 for the screens
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# Google's sdkmanager, only to fetch the SDK into the cache
ARG CMDLINE_TOOLS=commandlinetools-linux-17093898_latest.zip
RUN curl -fsSL -o /tmp/tools.zip "https://dl.google.com/android/repository/${CMDLINE_TOOLS}" \
    && unzip -q /tmp/tools.zip -d /opt/android-tools && rm /tmp/tools.zip

# Phones with 64-bit and 32-bit ARM processors
RUN rustup target add aarch64-linux-android armv7-linux-androideabi

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 \
    ANDROID_HOME=/cache/android-sdk \
    NDK_HOME=/cache/android-sdk/ndk/27.3.13750724 \
    GRADLE_USER_HOME=/cache/gradle \
    PATH=/opt/android-tools/cmdline-tools/bin:$PATH
WORKDIR /src
