#!/bin/sh
# Build the wallpapers: render the variants, then pack them with wallpapper,
# once per schedule (appearance, sun, clock).
#
# wallpapper is built from source because its Homebrew formula no longer
# installs on current Homebrew.
set -eu
cd "$(dirname "$0")"

version=1.7.4
sha256=5d099a7b09948307ccab4aca046e90ef5456c13cb826498a5a871205adb57afd
source_dir=.tools/wallpapper-$version
tool=$source_dir/.build/release/wallpapper

if [ ! -x "$tool" ]; then
	mkdir -p .tools
	curl -sSL -o .tools/wallpapper.tar.gz \
		"https://github.com/mczachurski/wallpapper/archive/$version.tar.gz"
	echo "$sha256  .tools/wallpapper.tar.gz" | shasum -a 256 -c -
	tar -xzf .tools/wallpapper.tar.gz -C .tools
	swift build --configuration release --package-path "$source_dir"
fi

python3 color-grid.py --series 12 --series-dir series
for schedule in appearance sun clock; do
	(cd series && "../$tool" -i "$schedule.json" -o "../OklchWallpaper-$schedule.heic")
	echo "Built OklchWallpaper-$schedule.heic"
done
