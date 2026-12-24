# SlowReverb Studio

**English** · [Français](README.fr.md)

64-bit Windows app: import an `.mp4`, `.mp3` or `.wav`, stack effects, listen in real time, export to 320 kbps MP3 or 24-bit WAV. FFmpeg is included. The interface is in French.

## Download

The binaries are on the [Releases](https://github.com/Ptijoy/SlowReverb-Studio/releases/latest) page:

- `SlowReverbStudio-1.1.0-portable.exe`: runs directly, no installation.
- `SlowReverbStudio-1.1.0-x64.msi`: installs the app with its shortcuts.

They are not signed: Windows SmartScreen may show a warning.

## Import from a link

Paste a link (YouTube, SoundCloud and other sites supported by yt-dlp, or a direct audio/video file), then click **Convertir** (Convert): the audio is loaded into the mixer, ready to be edited and exported. Only use content you have the right to download; some sites forbid it in their terms of use.

Sites change often. If links stop working, update the `yt-dlp` version in `requirements.txt` and rebuild.

## Usage

| Effect | Setting |
|---|---|
| Normal | resets everything |
| Slowed / Ultra Slowed | 0.85× / 0.70× (pitch follows speed) |
| Sped Up / Ultra Sped Up | 1.20× / 1.35× |
| Vitesse / pitch (speed / pitch) | free setting from 0.50× to 1.60× |
| Réverb (reverb) | intensity 0 to 100% |
| Bass Boost | 0 to +15 dB below about 110 Hz |

Shortcuts: `Space` play/pause, `Ctrl+O` import, `Ctrl+E` export.

## Building

Requirements: Python 3.12 (`py` launcher), .NET SDK 6 or later, an Internet connection on the first run.

```powershell
.\build.bat
```

The script installs the dependencies, runs the tests, generates the icon, builds and tests the binaries, then creates in `dist\`:

- `SlowReverbStudio-1.1.0-portable.exe`
- `SlowReverbStudio-1.1.0-x64.msi`

If the project folder has a very long path, give a short working folder: `.\build.bat -WorkDir C:\srs-build`.

## Running from source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python src\main.py
```

## Layout

| File | Role |
|---|---|
| `src/main.py` | entry point |
| `src/studio/dsp.py` | resampling, reverb, bass, limiter |
| `src/studio/media.py` | decoding and encoding with FFmpeg |
| `src/studio/web.py` | import from a link with yt-dlp |
| `src/studio/player.py` | real-time playback |
| `src/studio/window.py`, `widgets.py`, `style.py` | interface |
| `assets/make_icon.py` | icon generation |
| `installer/Product.wxs`, `License.rtf` | WiX 5 installer |
| `tests/test_audio.py` | audio tests |

Preview and export use the same engine: the exported file matches what you hear.

## Licences

Pedalboard and the bundled FFmpeg build are under GPL v3: if you redistribute the app, also provide its source code under GPL v3. The binaries are not signed, so Windows SmartScreen may show a warning.
