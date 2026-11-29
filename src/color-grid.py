#!/usr/bin/env python3
"""Render an OKLCH colour-grid wallpaper as Display P3 PNGs.

Columns step through hue, rows through lightness, at a fixed chroma. Colours
outside Display P3 are clipped per channel, as in the source palette, after
--chroma-fit optionally pulls their chroma part-way into range. Rows are
spread evenly between --lightest and --darkest.

With --mountain or --skyline the lower cells of each column are desaturated
into a grey mountain under the coloured sky; the mountain presets use it.

With --series it writes one of the named series: variants mixed evenly from
one preset to the next, plus one wallpapper input file per schedule. macOS
reads one schedule kind per HEIC (appearance, sun or clock), so each kind gets
its own file.
"""

import argparse
import json
import math
import re
import struct
import subprocess
import zlib
from datetime import datetime
from functools import partial
from pathlib import Path

P3_PROFILE = Path("/System/Library/ColorSync/Profiles/Display P3.icc")
COLS = 36
ROWS = 32
GAMUT_TOLERANCE = 1e-4
BLACK = (0.0, 0.0, 0.0)
# The day grid's rows are the first ROWS of a ramp two rows longer that ends on
# black, so it gets close to black without spending rows on it.
DAY = {
    "lightest": 1.05,
    "darkest": 1.05 * 2 / (ROWS + 1),
    "chroma": 0.28,
    "chroma_fit": 0.25,
    "shades": False,
    "flip": False,
    "lines": "shade",
    "line_drop": 0.22,
}
# Sky cells per column of the mountain as drawn on a 12 x 12 grid.
MOUNTAIN_SKYLINE = [8, 5, 7, 8, 9, 8, 8, 7, 4, 4, 5, 7]
MOUNTAIN_ROWS = 12
# The night grid ends on true black, which an OLED shows with its pixels off.
NIGHT = {
    "lightest": 0.22,
    "darkest": 0.0,
    "chroma": 0.0489,
    "shades": True,
    "flip": False,
    "lines": "shade",
    "line_drop": 0.08,
}


def night_mountain(lightest):
    """Return the night grid with a mountain, its top row raised to lightest.

    Chroma rises with the top row's lightness, which keeps the night grid's
    saturation.
    """
    chroma = NIGHT["chroma"] * lightest / NIGHT["lightest"]
    return {
        **NIGHT,
        "lightest": lightest,
        "chroma": chroma,
        "mountain": True,
        "sky_flip": True,
    }


PRESETS = {
    "day": DAY,
    "night": NIGHT,
    "mountain-day": {**DAY, "mountain": True, "sky_flip": False},
    "mountain-sunset": {**DAY, "mountain": True, "sky_flip": True},
    "mountain-dusk": night_mountain(0.38),
    "mountain-night": night_mountain(0.30),
    "mountain-midnight": night_mountain(0.22),
}
# Per series: the presets its path passes through, the number of evenly spaced
# steps along that path, and how many of them, from the start, are variants.
# 13 steps put three mixes between each pair of mountain presets; the mountain
# stops one step short of mountain-midnight.
SERIES = {
    "grid": (("day", "night"), 12, 12),
    "mountain": (
        (
            "mountain-day",
            "mountain-sunset",
            "mountain-dusk",
            "mountain-night",
            "mountain-midnight",
        ),
        13,
        12,
    ),
}
# Day variant above the first, darkest below the last. 15 keeps a full day grid
# in winter, when the sun stays under 30 degrees at mid-latitudes.
SUN_ALTITUDES = (15.0, -18.0)
SCHEDULE_LATITUDE = 40.0  # a generic mid-latitude, only used for sun bearings
DUSK_HOURS = (16.0, 23.0)  # first darker variant starts, darkest starts
DAWN_HOURS = (5.0, 8.0)  # first lighter variant starts, day variant starts
PIXELS_PER_METRE = round(144 / 0.0254)  # Retina: 144 dpi

OKLAB_TO_LMS = (
    (0.9999999985, 0.3963377922, 0.2158037581),
    (1.0000000089, -0.1055613423, -0.0638541748),
    (1.0000000547, -0.0894841821, -1.2914855379),
)
LINEAR_P3_TO_LMS = (
    (0.4813272644, 0.4620679070, 0.0564956059),
    (0.2288381331, 0.6532343805, 0.1179544017),
    (0.0839860249, 0.2242727954, 0.6922208556),
)
LMS_TO_OKLAB = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)
LMS_TO_LINEAR_P3 = (
    (3.1281110469, -2.2570754212, 0.1293047608),
    (-1.0911285339, 2.4132670828, -0.3221681426),
    (-0.0260136139, -0.5080276896, 1.5333166409),
)


def dot(matrix, vector):
    return [sum(m * v for m, v in zip(row, vector)) for row in matrix]


def clip(linear):
    """Return a linear P3 colour with each channel limited to what P3 can show."""
    return tuple(min(1.0, max(0.0, channel)) for channel in linear)


def encode_channel(linear):
    if linear <= 0.0031308:
        return round(255 * 12.92 * linear)
    return round(255 * (1.055 * linear ** (1 / 2.4) - 0.055))


def encode(colour):
    """Return a clipped linear P3 colour as 8-bit encoded bytes."""
    return bytes(encode_channel(channel) for channel in colour)


def oklab_to_linear_p3(lab):
    lms = [value**3 for value in dot(OKLAB_TO_LMS, lab)]
    return dot(LMS_TO_LINEAR_P3, lms)


def oklch_to_linear_p3(lightness, chroma, hue_degrees):
    hue = math.radians(hue_degrees)
    return oklab_to_linear_p3(
        (lightness, chroma * math.cos(hue), chroma * math.sin(hue))
    )


def p3_to_oklab(colour):
    lms = [max(0.0, value) ** (1 / 3) for value in dot(LINEAR_P3_TO_LMS, colour)]
    return dot(LMS_TO_OKLAB, lms)


def shade_line(drop, *cells):
    """Return the OKLab average of the given cells, drop darker (or lighter)."""
    labs = [p3_to_oklab(cell) for cell in cells]
    lightness, a, b = (sum(axis) / len(labs) for axis in zip(*labs))
    return clip(oklab_to_linear_p3((max(0.0, lightness - drop), a, b)))


def black_line(*_cells):
    return BLACK


def in_gamut(linear):
    return all(-GAMUT_TOLERANCE <= c <= 1 + GAMUT_TOLERANCE for c in linear)


def fit_chroma(lightness, chroma, hue_degrees):
    """Return the largest chroma up to the one given that Display P3 can show."""
    if in_gamut(oklch_to_linear_p3(lightness, chroma, hue_degrees)):
        return chroma
    low, high = 0.0, chroma
    for _ in range(24):
        middle = (low + high) / 2
        if in_gamut(oklch_to_linear_p3(lightness, middle, hue_degrees)):
            low = middle
        else:
            high = middle
    return low


def oklch_to_p3(lightness, chroma, hue_degrees, chroma_fit=0.0):
    """Convert to linear P3, clipping whatever the display cannot show.

    chroma_fit moves chroma towards the largest displayable value first: 0
    leaves it alone, so channels clip; 1 removes the need to clip.
    """
    if chroma_fit:
        fitted = fit_chroma(lightness, chroma, hue_degrees)
        chroma += (fitted - chroma) * chroma_fit
    return clip(oklch_to_linear_p3(lightness, chroma, hue_degrees))


def linspace(start, stop, count):
    if count == 1:
        return [start]
    return [start + (stop - start) * i / (count - 1) for i in range(count)]


def shade_rows(args, hues, lights):
    """Return rows that darken each hue towards black without changing its tint.

    The top row is fitted inside the display's range; lower rows scale chroma
    with lightness, which keeps saturation constant and every colour in range.
    """
    tops = [fit_chroma(args.lightest, args.chroma, hue) for hue in hues]
    return [
        [
            oklch_to_p3(light, top * light / args.lightest, hue)
            for hue, top in zip(hues, tops)
        ]
        for light in lights
    ]


def desaturate(colour):
    """Return the grey with the same OKLab lightness as a P3 colour."""
    lightness = p3_to_oklab(colour)[0]
    return clip(oklab_to_linear_p3([lightness, 0.0, 0.0]))


def mountain_skyline(cols, rows):
    """Return MOUNTAIN_SKYLINE redrawn for a grid of cols by rows cells.

    Depths are interpolated between the centres of the original columns, so a
    finer grid gets smoother slopes.
    """
    last = len(MOUNTAIN_SKYLINE) - 1
    skyline = []
    for col in range(cols):
        x = min(max((col + 0.5) * len(MOUNTAIN_SKYLINE) / cols - 0.5, 0), last)
        left = min(int(x), last - 1)
        near, far = MOUNTAIN_SKYLINE[left : left + 2]
        depth = near + (far - near) * (x - left)
        skyline.append(math.floor(depth * rows / MOUNTAIN_ROWS + 0.5))
    return skyline


def add_mountain(args, rows, skyline):
    """Return the rows with a grey mountain under a coloured sky.

    skyline gives the number of sky cells at the top of each column. The cells
    below them are desaturated in place. With args.sky_flip the sky takes its
    colours from the grid upside down, so it is darkest at the top.
    """
    if len(skyline) != len(rows[0]):
        raise SystemExit(f"The skyline needs {len(rows[0])} numbers, one per column.")
    sky = rows[::-1] if args.sky_flip else rows
    return [
        [
            above if r < depth else desaturate(cell)
            for above, cell, depth in zip(sky_row, row, skyline)
        ]
        for r, (sky_row, row) in enumerate(zip(sky, rows))
    ]


def grid_colours(args):
    """Return rows of P3 colours: hue across, lightness falling down."""
    hues = [360 * col / args.cols for col in range(args.cols)]
    if args.mirror:
        hues.reverse()
    lights = linspace(args.lightest, args.darkest, args.rows)
    if args.shades:
        rows = shade_rows(args, hues, lights)
    else:
        rows = [
            [oklch_to_p3(light, args.chroma, hue, args.chroma_fit) for hue in hues]
            for light in lights
        ]
    if args.flip:
        rows.reverse()
    skyline = args.skyline
    if args.mountain:
        skyline = mountain_skyline(args.cols, args.rows)
    return add_mountain(args, rows, skyline) if skyline else rows


def cell_size(extent, count, snap):
    """Return the cell width or height in pixels, rounded up to a multiple of snap."""
    return math.ceil(extent / count / snap) * snap


def main_display():
    """Return the main display's framebuffer width and height and its panel width.

    The framebuffer is what macOS draws into; in a scaled mode it is larger
    than the panel. An external display may not report a panel size, in which
    case the framebuffer width is returned for both.
    """
    report = subprocess.run(
        ["/usr/sbin/system_profiler", "SPDisplaysDataType", "-json"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    displays = [
        display
        for card in json.loads(report)["SPDisplaysDataType"]
        for display in card.get("spdisplays_ndrvs", [])
    ]
    if not displays:
        raise SystemExit("No display found; pass --width, --height and --snap.")
    main = next(
        (d for d in displays if d.get("spdisplays_main") == "spdisplays_yes"),
        displays[0],
    )
    width, height = (int(n) for n in re.findall(r"\d+", main["_spdisplays_pixels"])[:2])
    panel = re.findall(r"\d+", main.get("spdisplays_pixelresolution", ""))
    return width, height, int(panel[0]) if panel else width


def fit_display(args):
    """Fill in any of width, height and snap left unset from the main display.

    snap is the smallest framebuffer distance that maps to a whole number of
    panel pixels, so cell edges stay sharp when macOS scales the picture.
    """
    if None not in (args.width, args.height, args.snap):
        return
    width, height, panel = main_display()
    if args.snap is None:
        args.snap = width // math.gcd(width, panel)
    args.width = args.width or width
    args.height = args.height or height
    print(f"Display: {width}x{height} on a {panel} px wide panel; snap {args.snap}")


def same_colour(cell, *_neighbours):
    return cell


def tiles(colours, line=same_colour):
    """Return, per cell, its (body, right edge, bottom edge, corner) colours.

    A line takes the last pixel column and row of each cell. Its colour comes
    from the cells it divides; hue wraps round from the last column to the first.
    """
    grid = []
    for r, row in enumerate(colours):
        below = colours[min(r + 1, len(colours) - 1)]
        right = row[1:] + row[:1]
        below_right = below[1:] + below[:1]
        grid.append(
            [
                (c, line(c, r_), line(c, b_), line(c, r_, b_, br))
                for c, r_, b_, br in zip(row, right, below, below_right)
            ]
        )
    return grid


def mix_colour(start, end, amount):
    """Return the OKLab mix of two P3 colours; 0 and 1 return them unchanged."""
    if amount in (0, 1):
        return end if amount else start
    labs = zip(p3_to_oklab(start), p3_to_oklab(end))
    return clip(oklab_to_linear_p3([a + (b - a) * amount for a, b in labs]))


def mix_tiles(start, end, amount):
    return [
        [
            tuple(mix_colour(a, b, amount) for a, b in zip(tile_a, tile_b))
            for tile_a, tile_b in zip(row_a, row_b)
        ]
        for row_a, row_b in zip(start, end)
    ]


def scanlines(grid, width, height, snap=1):
    """Yield one raw scanline per pixel row.

    Overscan is centred, except that a snapped grid starts at the top left so
    every cell boundary stays on a multiple of snap.
    """
    cell_w = cell_size(width, len(grid[0]), snap)
    cell_h = cell_size(height, len(grid), snap)
    left = 0 if snap > 1 else (cell_w * len(grid[0]) - width) // 2
    top = 0 if snap > 1 else (cell_h * len(grid) - height) // 2
    crop = slice(left * 3, (left + width) * 3)
    bodies = [
        b"".join(body * (cell_w - 1) + right for body, right, _, _ in row)[crop]
        for row in grid
    ]
    edges = [
        b"".join(bottom * (cell_w - 1) + corner for _, _, bottom, corner in row)[crop]
        for row in grid
    ]
    for y in range(top, top + height):
        on_edge = y % cell_h == cell_h - 1
        yield (edges if on_edge else bodies)[y // cell_h]


def chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


def encode_png(grid, width, height, snap=1):
    grid = [[tuple(encode(part) for part in tile) for tile in row] for row in grid]
    lines = scanlines(grid, width, height, snap)
    raw = b"".join(b"\x00" + line for line in lines)
    profile = b"Display P3\x00\x00" + zlib.compress(P3_PROFILE.read_bytes(), 9)
    return b"".join(
        (
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)),
            chunk(b"iCCP", profile),
            chunk(b"pHYs", struct.pack(">IIB", PIXELS_PER_METRE, PIXELS_PER_METRE, 1)),
            chunk(b"IDAT", zlib.compress(raw, 9)),
            chunk(b"IEND", b""),
        )
    )


def line_style(args):
    return {
        "none": same_colour,
        "black": black_line,
        "shade": partial(shade_line, args.line_drop),
    }[args.lines]


def preset_tiles(args, name):
    variant = argparse.Namespace(**{**vars(args), **PRESETS[name]})
    return tiles(grid_colours(variant), line_style(variant))


def sun_azimuth(altitude, evening):
    """Return the sun's compass bearing at an altitude, on an equinox day."""
    latitude = math.radians(SCHEDULE_LATITUDE)
    cos_hour = math.sin(math.radians(altitude)) / math.cos(latitude)
    hour = math.acos(max(-1.0, min(1.0, cos_hour))) * (1 if evening else -1)
    bearing = math.atan2(math.sin(hour), math.cos(hour) * math.sin(latitude))
    return round((math.degrees(bearing) + 180) % 360, 2)


def flag_stills(entries, day, night):
    """Put the day and night files first and flag them as the light and dark stills.

    wallpapper stores images in order of first use but records each still by
    its entry's position, so the two numberings only agree when the flagged
    entries come first. Light at image 0 and dark at image 1 is also what
    Apple's own light and dark wallpapers use.
    """
    light = next(entry for entry in entries if entry["fileName"] == day)
    dark = next(entry for entry in entries if entry["fileName"] == night)
    rest = [entry for entry in entries if entry is not light and entry is not dark]
    light.update(isPrimary=True, isForLight=True)
    dark.update(isForDark=True)
    return [light, dark, *rest]


def sun_schedule(names):
    """Return wallpapper entries keyed to the sun's height, mirrored at dawn.

    The day file is also pinned to solar noon and the darkest to solar
    midnight, so sun heights outside SUN_ALTITUDES resolve to the two ends.
    """
    altitudes = linspace(*SUN_ALTITUDES, len(names))
    entries = [
        {"fileName": name, "altitude": round(alt, 2), "azimuth": sun_azimuth(alt, pm)}
        for pm in (True, False)
        for name, alt in zip(names, altitudes)
    ]
    peak = 90 - SCHEDULE_LATITUDE
    entries.append({"fileName": names[0], "altitude": peak, "azimuth": 180.0})
    entries.append({"fileName": names[-1], "altitude": -peak, "azimuth": 0.0})
    return flag_stills(entries, names[0], names[-1])


def clock_time(hours):
    """Return today's local time at a decimal hour, in wallpapper's format.

    wallpapper reads the hour back in the local time zone, so the stamp
    carries the local offset; a UTC stamp would shift every switch time.
    """
    minutes = round(hours * 60)
    moment = (
        datetime.now()
        .astimezone()
        .replace(hour=minutes // 60, minute=minutes % 60, second=0, microsecond=0)
    )
    return moment.strftime("%Y-%m-%dT%H:%M:%S%z")


def clock_schedule(names):
    """Return wallpapper entries that lighten at dawn and darken through dusk.

    macOS shows the entry with the latest time not after now and does not
    wrap past midnight: with nothing listed at 00:00 it shows the first image
    until the earliest entry. So the darkest file is listed again at 00:00.

    No stills are flagged. macOS ignores them in a clock file and shows the
    first image for both; without them it hides the Light and Dark options.
    """
    steps = len(names) - 1
    dawn = zip(names[-2::-1], linspace(*DAWN_HOURS, steps))
    dusk = zip(names[1:], linspace(*DUSK_HOURS, steps))
    midnight = [(names[-1], 0.0)]
    entries = [
        {"fileName": name, "time": clock_time(hours)}
        for name, hours in (*dawn, *dusk, *midnight)
    ]
    day = next(entry for entry in entries if entry["fileName"] == names[0])
    day["isPrimary"] = True
    return entries


def appearance_schedule(names):
    """Return wallpapper entries for a light and dark pair: day and darkest.

    This must stay a file of its own. Given a clock schedule and an appearance
    tag together, macOS follows the appearance tag and ignores the clock.
    """
    return [
        {"fileName": names[0], "isPrimary": True, "isForLight": True},
        {"fileName": names[-1], "isForDark": True},
    ]


SCHEDULES = {
    "appearance": appearance_schedule,
    "sun": sun_schedule,
    "clock": clock_schedule,
}


def series_tiles(args, presets, steps, count):
    """Yield the first count of steps grids spaced evenly along the presets' path."""
    anchors = [preset_tiles(args, name) for name in presets]
    for position in linspace(0, len(anchors) - 1, steps)[:count]:
        start = min(int(position), len(anchors) - 2)
        yield mix_tiles(anchors[start], anchors[start + 1], position - start)


def write_series(args):
    """Write a named series as PNGs, with a wallpapper file per schedule."""
    presets, steps, count = SERIES[args.series]
    folder = args.series_dir or Path("series") / args.series
    folder.mkdir(parents=True, exist_ok=True)
    names = [f"color-grid-{step:02d}.png" for step in range(count)]
    for name, grid in zip(names, series_tiles(args, presets, steps, count)):
        png = encode_png(grid, args.width, args.height, args.snap)
        (folder / name).write_bytes(png)
    for kind, schedule in SCHEDULES.items():
        entries = json.dumps(schedule(names), indent=2)
        (folder / f"{kind}.json").write_text(entries)
    kinds = ", ".join(SCHEDULES)
    print(f"{folder}: {count} variants; schedules: {kinds}")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, help="default: the main display")
    parser.add_argument("--height", type=int, help="default: the main display")
    parser.add_argument("--cols", type=int, default=COLS, help="hue steps")
    parser.add_argument("--rows", type=int, default=ROWS, help="lightness steps")
    parser.add_argument("--chroma", type=float, default=0.28)
    parser.add_argument(
        "--snap",
        type=int,
        help="round cell sizes up to a multiple of this many pixels; "
        "default: whatever keeps edges sharp on the main display",
    )
    parser.add_argument("--lightest", type=float, default=1.05)
    parser.add_argument("--darkest", type=float, default=0.15)
    parser.add_argument(
        "--chroma-fit",
        type=float,
        default=0.25,
        help="0 clips out-of-range colours, 1 reduces their chroma to fit",
    )
    parser.add_argument(
        "--lines",
        choices=("none", "black", "shade"),
        default="none",
        help="1 px dividers: black, or a darker shade of the cells they divide",
    )
    parser.add_argument(
        "--line-drop",
        type=float,
        default=0.22,
        help="how much darker shade lines are than their cells; negative lightens",
    )
    parser.add_argument(
        "--shades",
        action="store_true",
        help="scale chroma with lightness so rows are tinted shades of the top row",
    )
    parser.add_argument("--flip", action="store_true", help="darkest row at the top")
    parser.add_argument("--mirror", action="store_true", help="reverse the hue order")
    parser.add_argument(
        "--mountain",
        action="store_true",
        help="desaturate the cells under the built-in skyline into a grey mountain",
    )
    parser.add_argument(
        "--skyline",
        type=lambda text: [int(count) for count in text.split(",")],
        help="a skyline of your own: sky cells at the top of each column, as "
        "comma-separated counts",
    )
    parser.add_argument(
        "--sky-flip",
        action="store_true",
        help="over a mountain, colour the sky from the grid upside down",
    )
    parser.add_argument(
        "--preset",
        choices=tuple(PRESETS),
        help="render one of the named grids instead of the colour options",
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--series",
        choices=tuple(SERIES),
        help="write a series of evenly mixed variants with its schedule files",
    )
    parser.add_argument("--series-dir", type=Path, help="default: series/NAME")
    return parser.parse_args()


def main():
    args = parse_args()
    fit_display(args)
    if args.series:
        write_series(args)
        return
    output = args.output or Path(f"color-grid-{args.width}x{args.height}.png")
    if args.preset:
        grid = preset_tiles(args, args.preset)
    else:
        grid = tiles(grid_colours(args), line_style(args))
    output.write_bytes(encode_png(grid, args.width, args.height, args.snap))
    cell_w = cell_size(args.width, args.cols, args.snap)
    cell_h = cell_size(args.height, len(grid), args.snap)
    print(f"{output}: {args.cols}x{len(grid)} cells of {cell_w}x{cell_h} px")


if __name__ == "__main__":
    main()
