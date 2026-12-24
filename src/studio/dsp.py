from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from pedalboard import LowShelfFilter, Reverb

SPEED_MIN = 0.50
SPEED_MAX = 1.60
BASS_MAX_DB = 15.0

PRESETS = {
    "Normal": 1.00,
    "Slowed": 0.85,
    "Ultra Slowed": 0.70,
    "Sped Up": 1.20,
    "Ultra Sped Up": 1.35,
}

_TAPS = 32
_HALF = _TAPS // 2
_PHASES = 1024
_CEILING = 0.97
_LOOKAHEAD = 441
_HOLD = 4410
_REVERB_TAIL_SECONDS = 4.0


@dataclass(frozen=True)
class Settings:
    speed: float = 1.0
    reverb_enabled: bool = False
    reverb_amount: float = 0.35
    bass_enabled: bool = False
    bass_db: float = 6.0


@lru_cache(maxsize=64)
def _sinc_table(cutoff):
    offsets = np.arange(_TAPS) - (_HALF - 1)
    fractions = np.arange(_PHASES + 1) / _PHASES
    x = offsets[None, :] - fractions[:, None]
    window = np.where(np.abs(x) < _HALF, 0.5 + 0.5 * np.cos(np.pi * x / _HALF), 0.0)
    table = cutoff * np.sinc(cutoff * x) * window
    table /= table.sum(axis=1, keepdims=True)
    return table.astype(np.float32)


def _sliding_min(values, width):
    count = len(values) - width + 1
    padded = np.concatenate([values, np.ones((-len(values)) % width)])
    blocks = padded.reshape(-1, width)
    forward = np.minimum.accumulate(blocks, axis=1).ravel()
    backward = np.minimum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    return np.minimum(backward[:count], forward[width - 1 : width - 1 + count])


class Limiter:
    latency = _LOOKAHEAD

    def __init__(self):
        self.reset()

    def reset(self):
        self._delay = np.zeros((_LOOKAHEAD, 2), dtype=np.float32)
        self._gains = np.ones(_HOLD - 1)
        self._mins = np.ones(_LOOKAHEAD - 1)

    def process(self, block):
        peak = np.abs(block).max(axis=1).astype(np.float64)
        gains = np.concatenate([self._gains, np.minimum(1.0, _CEILING / np.maximum(peak, 1e-9))])
        self._gains = gains[-(_HOLD - 1) :]
        mins = np.concatenate([self._mins, _sliding_min(gains, _HOLD)])
        self._mins = mins[-(_LOOKAHEAD - 1) :]
        total = np.concatenate([[0.0], np.cumsum(mins)])
        smooth = (total[_LOOKAHEAD:] - total[:-_LOOKAHEAD]) / _LOOKAHEAD
        delayed = np.concatenate([self._delay, block])
        self._delay = delayed[-_LOOKAHEAD:]
        output = delayed[: len(block)] * smooth[:, None].astype(np.float32)
        return np.clip(output, -1.0, 1.0)


class Engine:
    def __init__(self, audio, sample_rate):
        self.sample_rate = sample_rate
        self.length = len(audio)
        self._source = np.zeros((self.length + 2 * _TAPS, 2), dtype=np.float32)
        self._source[_TAPS : _TAPS + self.length] = audio
        self._reverb = Reverb(damping=0.5, width=1.0)
        self._bass = LowShelfFilter(cutoff_frequency_hz=110.0, gain_db=0.0, q=0.707)
        self._limiter = Limiter()
        self.seek(0)

    def seek(self, position):
        self.position = float(min(max(position, 0), self.length))
        self._reverb.reset()
        self._bass.reset()
        self._limiter.reset()
        self._reverb_active = False
        self._bass_active = False
        self._tail = None
        self.finished = False

    def _resample(self, frames, speed):
        cutoff = 1.0 if speed <= 1.0 else round(0.95 / speed, 3)
        table = _sinc_table(cutoff)
        positions = self.position + np.arange(frames) * speed
        base = np.floor(positions).astype(np.int64)
        phase = np.rint((positions - base) * _PHASES).astype(np.int64)
        start = base + _TAPS - (_HALF - 1)
        indices = np.minimum(start[:, None] + np.arange(_TAPS), len(self._source) - 1)
        output = np.einsum("ij,ijk->ik", table[phase], self._source[indices])
        output[positions >= self.length] = 0.0
        self.position = min(self.position + frames * speed, float(self.length))
        return output

    def process(self, frames, settings):
        block = self._resample(frames, settings.speed)

        if settings.bass_enabled and settings.bass_db > 0:
            if not self._bass_active:
                self._bass.reset()
            self._bass.gain_db = settings.bass_db
            block = self._bass.process(block.T, self.sample_rate, reset=False).T
            self._bass_active = True
        else:
            self._bass_active = False

        if settings.reverb_enabled and settings.reverb_amount > 0:
            if not self._reverb_active:
                self._reverb.reset()
            amount = settings.reverb_amount
            self._reverb.room_size = 0.35 + 0.55 * amount
            self._reverb.wet_level = 0.45 * amount
            self._reverb.dry_level = 0.5 - 0.15 * amount
            block = self._reverb.process(block.T, self.sample_rate, reset=False).T
            self._reverb_active = True
        else:
            self._reverb_active = False

        block = self._limiter.process(block)

        if self.position >= self.length:
            if self._tail is None:
                seconds = _REVERB_TAIL_SECONDS if self._reverb_active else 0.0
                self._tail = int(seconds * self.sample_rate) + self._limiter.latency
            else:
                self._tail -= frames
            self.finished = self._tail <= 0
        return block


class Cancelled(Exception):
    pass


def render(audio, sample_rate, settings, progress=None, cancelled=None):
    engine = Engine(audio, sample_rate)
    chunks = []
    while not engine.finished:
        if cancelled and cancelled():
            raise Cancelled()
        chunks.append(engine.process(4096, settings))
        if progress:
            progress(engine.position / max(engine.length, 1))
    output = np.concatenate(chunks)[Limiter.latency :]
    body = int(np.ceil(len(audio) / settings.speed))
    audible = np.flatnonzero(np.abs(output).max(axis=1) > 2e-4)
    end = max(body, audible[-1] + 1 if len(audible) else 0)
    return output[:end]
