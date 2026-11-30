#!/bin/sh
# Build the wallpapers: render each series of variants, then pack it with
# wallpapper, once per schedule (appearance, sun, clock).
#
# wallpapper comes from Homebrew (the mczachurski/wallpapper tap). Without
# Homebrew, the build compiles the same version from the vendor/wallpapper
# submodule.
set -eu
cd "$(dirname "$0")"

formula=mczachurski/wallpapper/wallpapper
source_dir=vendor/wallpapper

# Print the path of the wallpapper to pack with, installing or building it
# if it is missing.
find_tool() {
	if ! command -v wallpapper >/dev/null && command -v brew >/dev/null; then
		brew install "$formula" >&2 ||
			echo "brew install failed; building $source_dir instead" >&2
	fi
	if command -v wallpapper; then
		return
	fi
	if [ ! -f "$source_dir/Package.swift" ]; then
		git submodule update --init "$source_dir" >&2
	fi
	swift build --configuration release --package-path "$source_dir" >&2
	echo "$PWD/$source_dir/.build/release/wallpapper"
}

# Render the series named $1 and pack it into wallpapers/$2-SCHEDULE.heic.
build_series() {
	python3 src/color-grid.py --series "$1"
	for schedule in appearance sun clock; do
		output=wallpapers/$2-$schedule.heic
		(cd "series/$1" && "$tool" -i "$schedule.json" -o "../../$output")
		echo "Built $output"
	done
}

tool=$(find_tool)
echo "Packing with $tool"
mkdir -p wallpapers

build_series grid OklchWallpaper
build_series mountain OklchWallpaper-mountain
