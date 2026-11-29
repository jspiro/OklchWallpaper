#!/bin/sh
# Build the wallpapers: render the variants, then pack them with wallpapper,
# once per schedule (appearance, sun, clock).
#
# wallpapper is a submodule built from source because its Homebrew formula no
# longer installs on current Homebrew.
set -eu
cd "$(dirname "$0")"

source_dir=vendor/wallpapper
tool=$source_dir/.build/release/wallpapper

if [ ! -f "$source_dir/Package.swift" ]; then
	git submodule update --init "$source_dir"
fi
swift build --configuration release --package-path "$source_dir"

python3 color-grid.py --series 12 --series-dir series
for schedule in appearance sun clock; do
	(cd series && "../$tool" -i "$schedule.json" -o "../OklchWallpaper-$schedule.heic")
	echo "Built OklchWallpaper-$schedule.heic"
done
