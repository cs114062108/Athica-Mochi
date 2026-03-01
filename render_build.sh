#!/usr/bin/env bash
# 結束於任何錯誤
set -o errexit

# 安裝 Python 依賴
pip install -r requirements.txt

# 下載並安裝 FFmpeg 二進位檔
# 我們下載靜態編譯版本，這樣就不需要 sudo 權限
mkdir -p ffmpeg_bin
cd ffmpeg_bin
curl -O https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz
tar xvf ffmpeg-release-amd64-static.tar.xz --strip-components=1
cd ..

# 確保路徑已加入環境變數（這部分也可以在 Render 後台設定）
export PATH=$PATH:$(pwd)/ffmpeg_bin