import functools
import http.server
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from studio import media, web
from studio.dsp import PRESETS, Cancelled, Engine, Limiter, Settings, render

RATE = 48000


def tone(frequency, seconds=2.0, level=0.5):
    time = np.arange(int(seconds * RATE)) / RATE
    wave = (level * np.sin(2 * np.pi * frequency * time)).astype(np.float32)
    return np.stack([wave, wave], axis=1)


def dominant(audio):
    segment = audio[RATE // 4 : RATE // 4 + RATE, 0]
    spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment))))
    return np.argmax(spectrum) * RATE / len(segment)


def rms(audio):
    return float(np.sqrt(np.mean(audio[RATE // 2 : RATE] ** 2)))


class DspTests(unittest.TestCase):
    def test_normal_is_transparent(self):
        source = tone(440)
        np.testing.assert_allclose(render(source, RATE, Settings()), source, atol=1e-5)

    def test_presets_change_duration_and_pitch(self):
        source = tone(1000, 3.0)
        for name, speed in PRESETS.items():
            output = render(source, RATE, Settings(speed=speed))
            self.assertAlmostEqual(len(output) / len(source), 1 / speed, places=3, msg=name)
            self.assertAlmostEqual(dominant(output), 1000 * speed, delta=2, msg=name)

    def test_streaming_matches_across_block_sizes(self):
        source = tone(300)
        settings = Settings(speed=0.85, reverb_enabled=True, bass_enabled=True)
        results = []
        for size in (512, 4096):
            engine = Engine(source, RATE)
            results.append(np.concatenate([engine.process(size, settings) for _ in range(65536 // size)]))
        np.testing.assert_allclose(results[0], results[1], atol=2e-3)

    def test_bass_boost_gain(self):
        low = tone(40, level=0.1)
        high = tone(4000, level=0.1)
        settings = Settings(bass_enabled=True, bass_db=9)
        self.assertGreater(rms(render(low, RATE, settings)) / rms(low), 2.3)
        self.assertAlmostEqual(rms(render(high, RATE, settings)) / rms(high), 1.0, delta=0.05)

    def test_reverb_adds_tail(self):
        source = tone(440, 1.0)
        output = render(source, RATE, Settings(reverb_enabled=True, reverb_amount=0.8))
        self.assertGreater(len(output), len(source) + RATE // 2)
        self.assertGreater(float(np.abs(output[len(source) + 2000 :]).max()), 0.01)

    def test_limiter_holds_ceiling_without_distorting(self):
        source = tone(50, level=0.9)
        output = render(source, RATE, Settings(bass_enabled=True, bass_db=15))
        self.assertLessEqual(float(np.abs(output).max()), 0.98)
        segment = output[RATE // 2 : RATE // 2 + RATE, 0]
        spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment))))
        harmonics = spectrum[80:400].max()
        self.assertLess(harmonics / spectrum.max(), 0.02)

    def test_limiter_never_overshoots_transients(self):
        noise = np.random.default_rng(1).uniform(-4, 4, (20000, 2)).astype(np.float32)
        limiter = Limiter()
        output = np.concatenate([limiter.process(noise[i : i + 700]) for i in range(0, 20000, 700)])
        self.assertLessEqual(float(np.abs(output).max()), 0.9701)

    def test_cancel(self):
        with self.assertRaises(Cancelled):
            render(tone(440), RATE, Settings(), cancelled=lambda: True)


class MediaTests(unittest.TestCase):
    def test_round_trip_every_input_and_output(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder) / "dossier é"
            folder.mkdir()
            wav = folder / "source été.wav"
            media.encode(tone(440), RATE, wav)
            mp3 = folder / "source.mp3"
            media.encode(tone(440), RATE, mp3)
            mp4 = folder / "video.mp4"
            subprocess.run(
                [media.ffmpeg_path(), "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=2",
                 "-i", str(wav), "-shortest", "-c:v", "libx264", "-c:a", "aac", str(mp4)],
                check=True,
            )
            for path in (wav, mp3, mp4):
                audio, rate = media.decode(path)
                self.assertEqual(rate, RATE)
                self.assertAlmostEqual(len(audio) / rate, 2.0, delta=0.1, msg=path.suffix)
                self.assertAlmostEqual(dominant(audio), 440, delta=2, msg=path.suffix)
            self.assertEqual(list(folder.glob("*.part")), [])

    def test_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "broken.mp3"
            broken.write_bytes(b"not audio")
            for path in (broken, Path(folder) / "missing.wav", Path(folder) / "file.txt"):
                with self.assertRaises(media.MediaError):
                    media.decode(path)

    def test_cancelled_export_keeps_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "keep.wav"
            target.write_bytes(b"original")
            with self.assertRaises(Cancelled):
                media.encode(tone(440), RATE, target, cancelled=lambda: True)
            self.assertEqual(target.read_bytes(), b"original")
            self.assertEqual(len(list(Path(folder).iterdir())), 1)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *arguments):
        pass


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        media.encode(tone(440), RATE, Path(cls.folder.name) / "morceau.mp3")
        handler = functools.partial(QuietHandler, directory=cls.folder.name)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.folder.cleanup()

    def test_fetch_direct_link(self):
        ratios = []
        name, audio, rate = web.fetch(f"{self.base}/morceau.mp3", progress=ratios.append)
        self.assertEqual(name, "morceau")
        self.assertAlmostEqual(dominant(audio), 440, delta=2)
        self.assertEqual(ratios[-1], 1.0)

    def test_fetch_errors(self):
        for url in ("", "file:///C:/Windows/win.ini", "ftp://example.org/a.mp3", "pas un lien", f"{self.base}/absent.mp3"):
            with self.assertRaises(media.MediaError, msg=url):
                web.fetch(url)

    def test_fetch_cancel(self):
        with self.assertRaises(Cancelled):
            web.fetch(f"{self.base}/morceau.mp3", cancelled=lambda: True)

    def test_safe_name(self):
        self.assertEqual(web.safe_name('a/b:c*"d" .'), "a b c d")
        self.assertEqual(web.safe_name("CON"), "_CON")
        self.assertEqual(web.safe_name(None), "audio")


if __name__ == "__main__":
    unittest.main()
