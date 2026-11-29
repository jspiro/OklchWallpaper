#!/bin/sh
# Build the wallpapers: render each series of variants, then pack it with
# wallpapper, once per schedule (appearance, sun, clock).
#
# wallpapper is a submodule built from source because its Homebrew formula no
# longer installs on current Homebrew.
set -eu
cd "$(dirname "$0")"

source_dir=vendor/wallpapper
tool=$PWD/$source_dir/.build/release/wallpapper

# Render the series named $1 and pack it into wallpapers/$2-SCHEDULE.heic.
build_series() {
	python3 src/color-grid.py --series "$1"
	for schedule in appearance sun clock; do
		output=wallpapers/$2-$schedule.heic
		(cd "series/$1" && "$tool" -i "$schedule.json" -o "../../$output")
		echo "Built $output"
	done
}

if [ ! -f "$source_dir/Package.swift" ]; then
	git submodule update --init "$source_dir"
fi
swift build --configuration release --package-path "$source_dir"
mkdir -p wallpapers

build_series grid OklchWallpaper
build_series mountain OklchWallpaper-mountain
