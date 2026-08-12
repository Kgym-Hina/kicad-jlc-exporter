#!/bin/zsh

set -euo pipefail

script_dir="${0:A:h}"
project_dir="${script_dir:h}"
dist_dir="$project_dir/dist"
pcm_zip="$dist_dir/kicad-jlc-exporter-0.1.0-pcm.zip"
external_zip="$dist_dir/kicad-jlc-exporter-0.1.0-external.zip"
staging_dir="$(mktemp -d -t kicad-jlc-exporter-pcm)"

cleanup() {
  rm -rf "$staging_dir"
}
trap cleanup EXIT

mkdir -p "$dist_dir" "$staging_dir/plugins"
cp "$project_dir/metadata.json" "$staging_dir/metadata.json"
cp "$project_dir/plugin/nextjlc_kicad/"*.py "$staging_dir/plugins/"

rm -f "$pcm_zip" "$external_zip"
(
  cd "$staging_dir"
  zip -qr "$pcm_zip" metadata.json plugins \
    -x '*/__pycache__/*' '*.pyc'
)
(
  cd "$project_dir"
  zip -qr "$external_zip" plugin/nextjlc_kicad README.md LICENSE LICENSES \
    -x '*/__pycache__/*' '*.pyc'
)

print "已生成 PCM 包：$pcm_zip"
print "已生成手动 External Plugin 包：$external_zip"
