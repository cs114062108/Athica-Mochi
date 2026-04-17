#!/usr/bin/env bash
# Ends with any error
set -o errexit

# Install Python dependencies
pip install -r requirements.txt

# 下載並安裝 FFmpeg 二進位檔
# Download and install the FFmpeg binary file
# We download the statically compiled version, so we don't need sudo privileges.
mkdir -p ffmpeg_bin
cd ffmpeg_bin
curl -O https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz
tar xvf ffmpeg-release-amd64-static.tar.xz --strip-components=1
cd ..

# Ensure the path has been added to the environment variables (this can also be set in the Render backend).
export PATH=$PATH:$(pwd)/ffmpeg_bin