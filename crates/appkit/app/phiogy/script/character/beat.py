"""The trailer's stand-in sound (data/character/trailer.tsv): a beat made in code, so the
trailer has something to be cut on - drums by their steps, a bass on each bar's note, a run
of notes over it; under a card the drums drop out, a chord is held and a rush of noise rises
into the next cut. No music of the show exists yet; this is not it."""
import math
import wave

import numpy

RATE = 44100


def pitch(note):
    """A note's number as cycles a second."""
    return 440.0 * 2 ** ((note - 69) / 12)


def span(seconds):
    return numpy.arange(int(seconds * RATE)) / RATE


def kick():
    t = span(0.36)
    return numpy.sin(2 * math.pi * numpy.cumsum(45 + 115 * numpy.exp(-t * 28)) / RATE) * numpy.exp(-t * 7)


def clap(luck):
    t = span(0.22)
    noise = luck.standard_normal(t.size)
    return numpy.diff(noise, prepend=0.0) * numpy.exp(-t * 20) * 0.55


def hat(luck):
    t = span(0.05)
    return numpy.diff(luck.standard_normal(t.size), n=2, prepend=(0.0, 0.0)) * numpy.exp(-t * 80) * 0.11


def plucked(note, seconds, overtones, fade):
    """A note of some overtones, dying away."""
    t = span(seconds)
    return sum(numpy.sin(2 * math.pi * pitch(note) * k * t) / k for k in overtones) * numpy.exp(-t * fade)


def held(notes, seconds):
    """A chord held, swelling in and out."""
    t = span(seconds)
    return sum(numpy.sin(2 * math.pi * pitch(note) * t) for note in notes) * numpy.sin(math.pi * t / seconds) ** 0.6


def rush(luck, seconds):
    """Noise rising."""
    t = span(seconds)
    return numpy.diff(luck.standard_normal(t.size), prepend=0.0) * (t / seconds) ** 2.5


def laid(track, sound, at, left=1.0, right=1.0):
    """A sound added to the track from a moment on (seconds), each side as loud as said."""
    first = int(at * RATE)
    sound = sound[:max(0, track.shape[0] - first)]
    track[first:first + sound.size, 0] += sound * left
    track[first:first + sound.size, 1] += sound * right


def made(told, cuts, path):
    """The sound of a trailer written as a wave file: its table's rows and its cuts in order
    (kind, beats)."""
    one = lambda word: next(row[1:] for row in told if row[0] == word)
    tempo, bar, fine = (int(cell) for cell in one('beat'))
    key, bass, lead = int(one('key')[0]), [int(cell) for cell in one('bass')], [int(cell) for cell in one('lead')]
    drum = {row[1]: row[2] for row in told if row[0] == 'step'}
    loud = set(one('loud'))
    beat, step = 60 / tempo, 60 / tempo / fine
    luck = numpy.random.default_rng(64)
    track = numpy.zeros((int(sum(beats for _, beats in cuts) * beat * RATE) + RATE, 2))
    hit = {'kick': lambda: kick() * 0.9, 'clap': lambda: clap(luck), 'hat': lambda: hat(luck)}
    start = 0
    for kind, beats in cuts:
        for index in range(beats * fine):
            at, count = (start * fine + index) * step, start * fine + index
            root = key + bass[(count // (bar * fine)) % len(bass)]
            if kind in loud:
                for name, marks in drum.items():
                    if marks[count % len(marks)] == 'x':
                        laid(track, hit[name](), at)
                if count % 2 == 0:
                    laid(track, plucked(root, step * 1.9, (1, 2, 3, 4, 5), 5.0) * 0.30, at)
                side = count % 2
                laid(track, plucked(root + lead[count % len(lead)], step * 1.5, (1, 3, 5), 9.0) * 0.10, at, 1.0 - 0.6 * side, 0.4 + 0.6 * side)
        if kind not in loud:
            root = key + bass[(start // bar) % len(bass)]
            laid(track, held((root + 12, root + 15, root + 19, root + 24), beats * beat) * 0.07, start * beat)
            laid(track, plucked(root, beats * beat, (1, 2), 0.9) * 0.28, start * beat)
            laid(track, rush(luck, min(beats, 2) * beat) * 0.10, (start + beats - min(beats, 2)) * beat)
        elif start:
            laid(track, clap(luck) * 1.6 + numpy.pad(kick(), (0, 0))[:int(0.22 * RATE)], start * beat)
        start += beats
    end = span(1.6)
    laid(track, numpy.diff(luck.standard_normal(end.size), prepend=0.0) * numpy.exp(-end * 2.6) * 0.16, (start - cuts[-1][1]) * beat)
    track = numpy.tanh(track * 1.25)
    fade = int(1.2 * RATE)
    whole = int(start * beat * RATE)
    track = track[:whole]
    track[-fade:] *= numpy.linspace(1, 0, fade)[:, None]
    with wave.open(str(path), 'wb') as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((track * 32000).astype('<i2').tobytes())
    return path
