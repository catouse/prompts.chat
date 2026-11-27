#!/bin/sh
set -eu

output=${1:-dist}
python3 cloudflare-pages/generate.py "$output"
npx --yes pagefind@1.6.0 --site "$output" --glob 'p/*/index.html'
