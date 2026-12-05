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

# Fonksiyonun kendi paketinde modulleri ve veriyi tut: Vercel'de
# includeFiles yolu/eski build surumlerinden bagimsiz olsun.
rm -rf api/_runtime
mkdir -p api/_runtime/data
cp core.py search.py api/_runtime/
cp data/library.json api/_runtime/data/
cp static/index.html api/_runtime/index.html