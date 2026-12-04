#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Vercel'in statik katmanina medya ve arayüz dosyalarini kopyala.
rm -rf public
mkdir -p public
cp -r static public/static
cp -r clips public/clips
cp -r thumbs public/thumbs
cp static/index.html public/index.html