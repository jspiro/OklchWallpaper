# OklchWallpaper

A macOS wallpaper made of a 36 × 32 grid of flat colour cells, defined in
OKLCH. It comes in two designs, each running from a vivid day version to a
near-black night version: the plain grid, and the grid with a grey mountain
under a coloured sky. Each design comes in three files that differ in what
makes macOS switch between its variants.

| Grid | Mountain |
|---|---|
| ![The grid going from day to night and back](grid-day-night.png) | ![The mountain going from day to night and back](mountain-day-night.png) |

## Build

```sh
./build.sh
```

This writes three files per design. Set one as the wallpaper in System
Settings. The grid files are named as below; the mountain files are
`OklchWallpaper-mountain-appearance.heic` and so on.

| File | Switches on | Light and Dark options |
|---|---|---|
| `OklchWallpaper-appearance.heic` | light or dark mode (two variants) | work |
| `OklchWallpaper-sun.heic` | the sun's position (all variants) | work |
| `OklchWallpaper-clock.heic` | local time (all variants) | not tagged; macOS ignores them here |

Each design has 12 variants.

The appearance file is how Apple's current wallpapers work, and with
appearance set to Auto it changes at sunset and sunrise.

To redraw the two animations above from the built variants, run
`./animate.sh grid` and `./animate.sh mountain`. A second argument sets the
frames per second (default 24). This needs `ffmpeg`.

Requirements: macOS, Python 3 (standard library only), and a Swift
toolchain. [wallpapper](https://github.com/mczachurski/wallpapper) (MIT)
packs the PNGs and the schedule into the HEIC. It is a git submodule in
`vendor/wallpapper`, pinned to 1.7.4; the build fetches it if it is missing
and compiles it there.

## How the colours are chosen

Columns are 36 hues 10° apart. Rows are 32 evenly spaced lightness steps.

- **Day grid.** Lightness runs from 1.05 to 0.064 at chroma 0.28: the rows
  are the first 32 of a 34-step ramp that would end on black. Most of
  those colours are outside Display P3, so chroma is first pulled a quarter
  of the way into range and each channel is then clipped. This keeps the
  colours vivid while leaving every cell distinct.
- **Night grid.** Lightness runs from 0.22 to 0. Chroma scales with
  lightness, so each column is one tint fading to true black and every colour
  is inside Display P3. Each row has uniform lightness. On an OLED display the
  black rows are pixels switched off.
- **In between.** The other ten variants are equal OKLab mixes of the two,
  cell by cell.
- **Lines.** A 1 px line separates cells. Its colour is the OKLab average of
  the cells it divides, 0.22 darker by day and 0.08 darker by night, so
  night lines vanish where the cells reach black.

## The mountain

The mountain design desaturates the cells under a skyline in place, so each
grey keeps the lightness of the colour it replaces. The skyline was drawn on
a 12 × 12 grid and is interpolated for finer grids. The series follows a path
through five presets, with three equal OKLab mixes between each pair, and
stops one step short of the last, so its darkest variant is the mix just
before `mountain-midnight`:

| Preset | Grid | Sky |
|---|---|---|
| `mountain-day` | day grid | as the grid, lightest at the top |
| `mountain-sunset` | day grid | the grid's rows upside down, darkest at the top |
| `mountain-dusk` | night grid with its top row raised to 0.38 | upside down |
| `mountain-night` | night grid with its top row raised to 0.30 | upside down |
| `mountain-midnight` | night grid (0.22) | upside down |

Raising the night grid's top row raises its chroma in proportion, which keeps
its saturation. To render one preset as a PNG:

```sh
python3 color-grid.py --preset mountain-sunset --output mountain-sunset.png
```

## Schedules

**Sun.** The day variant shows while the sun is above 15°. The variants then
step 3° at a time down to 18° below the horizon, the darkest stays through
the night, and the steps run in reverse at dawn. The mountain's sunset preset
falls at 6° above the horizon and its dusk preset at 3° below. It needs Location Services. The
sun bearings in the file assume latitude 40° on an equinox day.

**Clock.** The variants switch at fixed local times:

| Time | Variant |
|---|---|
| 08:00 to 16:00 | day variant |
| 16:00 to 23:00 | one step darker every 42 minutes |
| 23:00 to 05:00 | darkest variant |
| 05:00 to 08:00 | one step lighter every 18 minutes |

## What macOS does with these files

Observed on macOS 27 with the files this project builds.

- **One schedule kind per file.** macOS reads a file as appearance, sun or
  clock. A file carrying both a clock schedule and an appearance tag behaves
  as an appearance file, and the clock schedule is ignored.
- **Light and Dark options.** They work in appearance and sun files. In a
  clock file they both show the first image, so the clock file leaves the
  tags out, and macOS then hides the two options.
- **Where the stills sit.** In the appearance and sun files the day grid is
  the first image and the darkest the second, as in Apple's own light and
  dark wallpapers.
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

Pass `--width`, `--height` and `--snap` to `color-grid.py` to target another
display. `color-grid.py --help` lists the options for single PNGs and the
experiments that led here.

## Limits

- HEIC is a lossy format. The cells are flat, so the error is small: in a
  test, 0.2% of pixels differed from the PNG by at most 3/255.
- The sun schedule has not been checked across seasons or latitudes.
- wallpapper 1.7.4 has two quirks the build works around: it records the
  light and dark stills by position in its input list, and it needs clock
  times stamped with the local UTC offset.
