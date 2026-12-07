"""A season's sky (acro.tsv's `tone` and `sky` rows): the colours a stage takes from its
city's own finished picture, and the night that picture floats in behind the stage. The stage
is pictured clear of any ground; the night is laid under it and the glow of bright things
drawn over both. Nothing of a city is drawn here: its picture is the designer's own."""
import colorsys
import functools
import math
import random

import numpy
from PIL import Image, ImageChops, ImageDraw, ImageFilter

DARK = 0.12   # a point of a picture no lighter than this, of 1, is the black round the city
CLEAR = 0.5   # and one no more solid than this is the clear round it
RIM = 0.07    # a city's picture fades out this far in from its edges, of its width (clouds are cut there)


def hexed(colour):
    return '#%02x%02x%02x' % tuple(int(round(min(1.0, max(0.0, c)) * 255)) for c in colour)


def triple(text):
    return tuple(int(text[k:k + 2], 16) / 255 for k in (1, 3, 5))


@functools.lru_cache(maxsize=2)
def read(picture):
    """A city's picture, its points as numbers of 1, and which of them are the city."""
    image = Image.open(picture).convert('RGBA')
    held = numpy.asarray(image).astype('float32') / 255
    return image, held, (held[..., 3] > CLEAR) & (held[..., :3].max(axis=2) > DARK)


@functools.lru_cache(maxsize=2)
def middle(picture):
    """The middle of the city in its picture, as shares across and down."""
    _, _, city = read(picture)
    down, across = numpy.nonzero(city)
    return float(across.mean() / city.shape[1]), float(down.mean() / city.shape[0])


@functools.lru_cache(maxsize=2)
def rimmed(picture):
    """A city's picture with its rim faded out (its clouds are cut at its edges)."""
    city, _, _ = read(picture)
    rim = Image.new('L', city.size, 0)
    ImageDraw.Draw(rim).rectangle((city.width * RIM, city.width * RIM, city.width * (1 - RIM), city.height - city.width * RIM), fill=255)
    out = city.copy()
    out.putalpha(ImageChops.multiply(city.getchannel('A'), rim.filter(ImageFilter.GaussianBlur(city.width * RIM / 2))))
    return out


def vivid(points):
    """Each point's hue (as an angle), how full its colour is and how light it is."""
    high, low = points.max(axis=1), points.min(axis=1)
    spread = numpy.where(high - low > 0, high - low, 1.0)
    red, green, blue = points[:, 0], points[:, 1], points[:, 2]
    hue = numpy.where(high == red, (green - blue) / spread % 6, numpy.where(high == green, (blue - red) / spread + 2, (red - green) / spread + 4)) / 6
    return hue * 2 * math.pi, numpy.where(high > 0, (high - low) / numpy.where(high > 0, high, 1.0), 0.0), high


def toned(picture, share, floor, night, lift):
    """A stage's colours read from its city's picture: its glow (the middle colour of the
    picture's most vivid points, made as light as it goes and lifted a share toward white),
    and its floor and the night behind in the picture's own middle hue, as light as the table
    says."""
    _, held, city = read(picture)
    points = held[city][:, :3]
    angle, full, light = vivid(points)
    weight = full * light
    top = points[weight >= numpy.quantile(weight, 1 - share)]
    glow = numpy.median(top, axis=0)
    hue = math.atan2((numpy.sin(angle) * weight).sum(), (numpy.cos(angle) * weight).sum()) / (2 * math.pi) % 1
    fullness = float(numpy.average(full, weights=weight + 1e-9))
    return {'glow': hexed(glow / glow.max() * (1 - lift) + lift), 'floor': hexed(colorsys.hsv_to_rgb(hue, fullness, floor)), 'night': hexed(colorsys.hsv_to_rgb(hue, fullness, night))}


def sky(size, tone, horizon):
    """The night: darkest overhead, lifting toward the horizon in the stage's glow, and
    falling away again below it (the stage floats)."""
    wide, tall = size
    night, glow = numpy.array(triple(tone['night'])), numpy.array(triple(tone['glow']))
    over, rim, under = night * 0.45, night * 2.1 + glow * 0.16, night * 0.55
    row = numpy.arange(tall)[:, None]
    above = (numpy.clip(row / max(horizon, 1.0), 0, 1)) ** 2.2
    below = numpy.clip((row - horizon) / max(tall - horizon, 1.0), 0, 1) ** 0.6
    colour = numpy.where(row <= horizon, over + (rim - over) * above, rim + (under - rim) * below)
    return Image.fromarray((numpy.clip(numpy.repeat(colour[:, None, :], wide, axis=1), 0, 1) * 255).astype('uint8'), 'RGB')


def starred(image, horizon, count, seed):
    """Stars over the horizon, the same ones for the same seed."""
    luck, draw = random.Random(seed), ImageDraw.Draw(image)
    wide, _ = image.size
    for _ in range(count):
        x, y, bright = luck.uniform(0, wide), luck.uniform(0, max(horizon, 1.0)) * luck.random() ** 0.5, luck.random() ** 3
        tint = int(70 + 185 * bright)
        draw.ellipse((x - bright, y - bright, x + bright, y + bright), fill=(tint, tint, min(255, tint + 14)))
    return image


def beamed(image, tone, foot, count, strength):
    """Beams of light standing up behind the stage, fanned from its foot, in its glow."""
    wide, tall = image.size
    layer = Image.new('L', image.size, 0)
    draw = ImageDraw.Draw(layer)
    reach = math.hypot(wide, tall)
    if not count:
        return image
    for k in range(count):
        lean = math.radians(-62 + 124 * (k + 0.5) / count)
        x = foot[0] + (k - (count - 1) / 2) * wide * 0.035
        open_ = math.radians(1.6)
        draw.polygon([(x, foot[1]), (x + math.sin(lean - open_) * reach, foot[1] - math.cos(lean - open_) * reach), (x + math.sin(lean + open_) * reach, foot[1] - math.cos(lean + open_) * reach)], fill=int(255 * strength))
    layer = layer.filter(ImageFilter.GaussianBlur(wide * 0.004))
    return Image.composite(Image.new('RGB', image.size, tuple(int(c * 255) for c in triple(tone['glow']))), image, layer)


def floated(image, picture, tone, where):
    """The city's own picture set in the night where the stage's camera sees it: its middle
    (pixels) and how wide. Only what of it falls in the picture is drawn, however large the
    whole would be; a halo in the stage's glow stands behind it."""
    city = rimmed(picture)
    (x, y), wide = where
    scale = wide / city.width
    left, top = x - wide / 2, y - city.height * scale / 2
    box = (max(0.0, -left / scale), max(0.0, -top / scale), min(city.width, (image.width - left) / scale), min(city.height, (image.height - top) / scale)) if wide >= 2 else (0, 0, 0, 0)
    if box[2] - box[0] < 1 or box[3] - box[1] < 1:
        return image
    part = city.resize((max(1, round((box[2] - box[0]) * scale)), max(1, round((box[3] - box[1]) * scale))), Image.LANCZOS, box=box)
    corner = (round(left + box[0] * scale), round(top + box[1] * scale))
    solid = part.getchannel('A')
    halo = Image.new('L', image.size, 0)
    halo.paste(solid, corner)
    halo = halo.filter(ImageFilter.GaussianBlur(image.width * 0.03)).point(lambda v: int(v * 0.35))
    image = Image.composite(Image.new('RGB', image.size, tuple(int(c * 255) for c in triple(tone['glow']))), image, halo)
    image.paste(part.convert('RGB'), corner, solid)
    return image


def night(size, tone, picture, where, horizon, foot, stars, beams, strength, soft, seed):
    """The whole plate behind a stage: sky, stars, the city (drawn a little soft: it is far,
    and out of focus), the beams."""
    image = starred(sky(size, tone, horizon), horizon, stars, seed)
    image = floated(image, picture, tone, where).filter(ImageFilter.GaussianBlur(size[0] * soft))
    return beamed(image, tone, foot, beams, strength)


def glowed(image, strength, spread, from_):
    """The glow round bright things: what is lighter than a threshold, spread and added."""
    held = numpy.asarray(image).astype(float) / 255
    bright = numpy.clip((held.max(axis=2, keepdims=True) - from_) / (1 - from_), 0, 1) * held
    halo = Image.fromarray((bright * 255).astype('uint8'), 'RGB').filter(ImageFilter.GaussianBlur(image.width * spread))
    wide = halo.filter(ImageFilter.GaussianBlur(image.width * spread * 4))
    return ImageChops.screen(ImageChops.screen(image, halo.point(lambda v: int(v * strength))), wide.point(lambda v: int(v * strength * 0.8)))


def cornered(image, dark):
    """The picture's corners drawn darker."""
    wide, tall = image.size
    x, y = numpy.meshgrid(numpy.linspace(-1, 1, wide), numpy.linspace(-1, 1, tall))
    shade = 1 - dark * numpy.clip((x * x + y * y) / 2, 0, 1) ** 1.4
    return Image.fromarray((numpy.asarray(image).astype(float) * shade[..., None]).astype('uint8'), 'RGB')


def finished(raw, behind, strength, spread, from_, dark):
    """A stage's picture finished: laid over its night, bright things glowing, corners dark."""
    whole = Image.alpha_composite(behind.convert('RGBA'), raw.convert('RGBA')).convert('RGB')
    return cornered(glowed(whole, strength, spread, from_), dark)
