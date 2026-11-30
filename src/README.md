# Building OklchWallpaper

Notes for running the generator yourself. The [main README](../README.md) has
the downloads and the colour theory. Run the commands below from the
repository root.

## Build

```sh
./build.sh
```

This sizes the wallpapers for the main display and writes six files to
`wallpapers/`. The grid files are named as below; the mountain files are
`OklchWallpaper-mountain-appearance.heic` and so on.

| File | Switches on | Light and Dark options |
|---|---|---|
| `OklchWallpaper-appearance.heic` | light or dark mode (two variants) | work |
| `OklchWallpaper-sun.heic` | the sun's position (all variants) | work |
| `OklchWallpaper-clock.heic` | local time (all variants) | not tagged; macOS ignores them here |

Requirements: macOS, Python 3 (standard library only), and
[wallpapper](https://github.com/mczachurski/wallpapper) (MIT), which packs
the PNGs and the schedule into the HEIC. The build uses the `wallpapper` on
your `PATH`, and installs it with Homebrew if it is missing:

```sh
brew tap mczachurski/wallpapper
brew install wallpapper
```

Without Homebrew, the build compiles the git submodule in
`vendor/wallpapper` instead, which needs a Swift toolchain. The submodule
is pinned to 1.9.0, the version the tap installs.

| Path | Holds |
|---|---|
| `src/color-grid.py` | the generator |
| `build.sh` | renders both series and packs the wallpapers |
| `animate.sh` | redraws the main README's animations |
| `wallpapers/` | the built wallpapers |
| `images/` | the animations |
| `vendor/wallpapper` | the packer, as a submodule, for building without Homebrew |

To render one preset as a PNG:

```sh
python3 src/color-grid.py --preset mountain-sunset --output mountain-sunset.png
```

To redraw the main README's animations from the built variants, run `./animate.sh grid` and
`./animate.sh mountain`. A second argument sets the frames per second
(default 12). This needs `ffmpeg`.

## What macOS does with these files

Observed on macOS 27 with the files this project builds.

- **One schedule kind per file.** macOS reads a file as appearance, sun or
  clock. A file carrying both a clock schedule and an appearance tag behaves
  as an appearance file, and the clock schedule is ignored.
- **Light and Dark options.** They work in appearance and sun files. A
  clock file cannot offer them. With the stills inside its `h24` tag, where
  a sun file keeps them in `solar`, macOS shows the first image at every
  hour and for both options. With the stills in a separate `apr` tag it
  follows the appearance and ignores the clock. So the clock file leaves
  them out, and macOS then hides the two options. Reported to Apple as
  FB25787943; once that is fixed the clock file can flag its stills too.
- **Where the stills sit.** In the appearance file the day grid is the first
  image and the darkest the second, as in Apple's own light and dark
  wallpapers. In the sun file the images run from day to darkest, and the
  file names the first and last as the light and dark stills.
- **Clock schedules do not wrap past midnight.** macOS shows the entry with
  the latest time that is not after now. With nothing listed at 00:00 it
  shows the first image from midnight until the earliest entry, so the
  darkest grid is listed at both 23:00 and 00:00.
- **Sun schedules follow the season.** The darkest grid arrives when the sun
  is 18° below the horizon: about 6:30pm in late November and 9:30pm in late
  June at latitude 40°. Use the clock file to pin it to an hour instead.
- **Testing.** Changing the system clock moves both the clock and the sun
  schedule. After rebuilding, select another wallpaper and then this one
  again so macOS reads the new file.

## Display fit

The build sizes the wallpaper for the main display. It reads the size macOS
draws at and the panel's own width, and rounds cell sizes up to the smallest
step that lands on whole panel pixels, so cell edges stay sharp in a scaled
display mode. Cells that overshoot are cut at the right and bottom edges.

For example, a display running at 1800 × 1182 points draws at 3600 × 2364
pixels on a 3024 px wide panel, an 84% downscale. Cell sizes are rounded to
multiples of 25 px: columns are 100 px, rows are 75 px, and the bottom row
is cut to 39 px.

Pass `--width`, `--height` and `--snap` to `src/color-grid.py` to target
another display. `src/color-grid.py --help` lists the options for single PNGs
and the experiments that led here.

## Limits

- HEIC is a lossy format. The cells are flat, so the error is small: in a
  test, 0.2% of pixels differed from the PNG by at most 3/255.
- The sun schedule has not been checked across seasons or latitudes.
- The build needs wallpapper 1.9.0 or later: older versions reject the
  `HH:MM:SS` clock times it writes.
