#!/bin/sh
# Write a looping animated PNG of a series: day to night and back again.
#
# Usage: ./animate.sh grid|mountain [frames per second, default 12]
# Run ./build.sh first; this reads the PNGs it leaves in series/.
set -eu
cd "$(dirname "$0")"

series=${1:?usage: ./animate.sh grid|mountain [frames per second]}
fps=${2:-12}
output=images/$series-day-night.png

frames=$(mktemp -d)
trap 'rm -rf "$frames"' EXIT

# The way back skips both ends, so neither is shown twice in a row.
forward=$(printf '%s\n' "series/$series"/color-grid-*.png)
back=$(printf '%s\n' "$forward" | sort -r | sed '1d;$d')
count=0
for frame in $forward $back; do
	ln -s "$PWD/$frame" "$frames/$(printf '%03d' "$count").png"
	count=$((count + 1))
done

mkdir -p images
ffmpeg -y -loglevel error -framerate "$fps" -i "$frames/%03d.png" \
	-plays 0 -f apng "$output"
echo "Wrote $output: $count frames at $fps per second"
