import threading

import sounddevice as sd

from .dsp import Engine, Settings


class Player:
    def __init__(self):
        self.settings = Settings()
        self.volume = 0.9
        self.playing = False
        self._engine = None
        self._stream = None
        self._lock = threading.Lock()

    def load(self, audio, sample_rate):
        self.close()
        self._engine = Engine(audio, sample_rate)

    @property
    def position(self):
        return self._engine.position if self._engine else 0.0

    def _callback(self, output, frames, time, status):
        with self._lock:
            output[:] = self._engine.process(frames, self.settings) * self.volume
            if self._engine.finished:
                self.playing = False
                raise sd.CallbackStop

    def play(self):
        if not self._engine or self.playing:
            return
        if self._stream is None:
            self._stream = sd.OutputStream(
                samplerate=self._engine.sample_rate,
                channels=2,
                dtype="float32",
                blocksize=1024,
                latency="high",
                callback=self._callback,
            )
        else:
            self._stream.stop()
        if self._engine.finished:
            self._engine.seek(0)
        self.playing = True
        try:
            self._stream.start()
        except sd.PortAudioError:
            self.playing = False
            self._discard_stream()
            raise

    def pause(self):
        self.playing = False
        if self._stream:
            try:
                self._stream.stop()
            except sd.PortAudioError:
                self._discard_stream()

    def stop(self):
        self.pause()
        self.seek(0)

    def seek(self, position):
        if self._engine:
            with self._lock:
                self._engine.seek(position)

    def check_device(self):
        if self.playing and self._stream and not self._stream.active:
            self.playing = False
            self._discard_stream()

    def _discard_stream(self):
        if self._stream:
            self._stream.close(ignore_errors=True)
            self._stream = None

    def close(self):
        self.playing = False
        self._discard_stream()
        self._engine = None
