# OklchWallpaper

A macOS wallpaper made of a 36 × 32 grid of flat colour cells, defined in
OKLCH. It comes in two designs, each running from a vivid day version to a
near-black night version: the plain grid, and the grid with a grey mountain
under a coloured sky.

| Grid | Mountain |
|---|---|
| ![The grid going from day to night and back](images/grid-day-night.png) | ![The mountain going from day to night and back](images/mountain-day-night.png) |

## Download

Each design comes in three files that differ in what makes macOS move between
its 12 variants. Download one and add it in System Settings under Wallpaper.

| Changes with | Grid | Mountain |
|---|---|---|
| Light and dark mode | [appearance](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-appearance.heic) | [appearance](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-mountain-appearance.heic) |
| The sun's position | [sun](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-sun.heic) | [sun](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-mountain-sun.heic) |
| The time of day | [clock](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-clock.heic) | [clock](https://github.com/jspiro/OklchWallpaper/raw/main/wallpapers/OklchWallpaper-mountain-clock.heic) |

The Light and Dark options in System Settings work with the appearance and
sun files. The clock files always follow the time.

The files were made for a 14-inch MacBook Pro with an OLED display, at Retina
resolution (3600 × 2364 pixels). The night versions fade to true black, which
an OLED shows with its pixels off. They work on other displays, scaled;
[build your own](#build) for cell edges that stay sharp on yours.

## When they change

**Sun.** The day variant shows while the sun is above 15°. The variants then
step 3° at a time down to 18° below the horizon, the darkest stays through
the night, and the steps run in reverse at dawn. The mountain's sunset preset
falls at 6° above the horizon and its dusk preset at 3° below. It needs
Location Services. The sun bearings in the file assume latitude 40° on an
equinox day.

**Clock.** The variants switch at fixed local times:

| Time | Variant |
|---|---|
| 08:00 to 16:00 | day variant |
| 16:00 to 23:00 | one step darker every 42 minutes |
| 23:00 to 05:00 | darkest variant |
| 05:00 to 08:00 | one step lighter every 18 minutes |

The appearance files hold only the day and the darkest variant. With
appearance set to Auto they change at sunset and sunrise, which is how Apple's
current wallpapers work.

## Colour theory

**OKLCH.** Every colour here is picked by three numbers: lightness, chroma
(how colourful) and hue. OKLCH is built so that equal steps in those numbers
look like equal steps to the eye, which RGB and HSL are not. A row of the grid
is one lightness at every hue, and a column is one hue at every lightness, so
the grid reads as even in both directions. Columns are 36 hues 10° apart and
rows are 32 evenly spaced lightness steps.

**What a display can show.** Display P3 cannot show every OKLCH colour. At a
fixed chroma of 0.28 most of the day grid falls outside it. There are two ways
back in: reduce chroma until the colour fits, which is accurate but dull, or
clip each channel, which is vivid but pushes neighbouring cells to the same
colour. The day grid does a quarter of the first and then the second, which
keeps the colours vivid while leaving every cell distinct.

**Day grid.** Lightness runs from 1.05 to 0.064. The rows are the first 32 of
a 34-step ramp that would end on black, so the grid gets close to black
without spending rows on it.

**Night grid.** Lightness runs from 0.22 to 0. Chroma shrinks in proportion to
lightness, which holds saturation constant: each column is one tint fading to
black, and every colour is inside Display P3. The last rows are true black,
which an OLED display shows with its pixels switched off.

**In between.** The other ten variants are equal mixes of day and night, cell
by cell, in OKLab, the same space in rectangular form. A straight line there
is an even fade to the eye. Colours stay unrounded until the image is written:
near black, two neighbouring 8-bit values are far apart in OKLab, and mixing
from rounded values makes dark cells jump.

**Lines.** A 1 px line separates cells. Its colour is the OKLab average of the
cells it divides, 0.22 darker by day and 0.08 darker by night, so it belongs
to its neighbours and vanishes where they reach black.

**The mountain.** The cells under a skyline are desaturated in place: chroma
goes to zero and lightness stays, so each grey is as light as the colour it
replaces and the grid's lightness steps carry through sky and mountain. The
series follows a path through five presets with three equal OKLab mixes
between each pair, and stops one step short of the last, so its darkest
variant is the mix just before `mountain-midnight`:

| Preset | Grid | Sky |
|---|---|---|
| `mountain-day` | day grid | as the grid, lightest at the top |
| `mountain-sunset` | day grid | the grid's rows upside down, darkest at the top |
| `mountain-dusk` | night grid with its top row raised to 0.38 | upside down |
| `mountain-night` | night grid with its top row raised to 0.30 | upside down |
| `mountain-midnight` | night grid (0.22) | upside down |

Raising the night grid's top row raises its chroma in proportion, which keeps
its saturation. The skyline was drawn on a 12 × 12 grid and is interpolated
for finer grids.

## Build

`./build.sh` sizes the wallpapers for your main display and writes them to
`wallpapers/`. It needs macOS, Python 3 and a Swift toolchain.
[src/README.md](src/README.md) covers the build, the generator's options, how
macOS treats these files, and the limits.

## Licence

Free to use, share, fork and modify for non-commercial purposes; not for
sale. The wallpapers and animations are under CC BY-NC 4.0 and the code under
PolyForm Noncommercial 1.0.0. See [LICENSE.md](LICENSE.md).
