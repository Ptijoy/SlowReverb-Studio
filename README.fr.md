# SlowReverb Studio

[English](README.md) · **Français**

Application Windows 64 bits : import d'un `.mp4`, `.mp3` ou `.wav`, effets cumulables, écoute en temps réel, export en MP3 320 kbps ou WAV 24 bits. FFmpeg est inclus.

## Télécharger

Les binaires sont dans la page [Releases](https://github.com/Ptijoy/SlowReverb-Studio/releases/latest) :

- `SlowReverbStudio-1.1.0-portable.exe` : se lance directement, sans installation.
- `SlowReverbStudio-1.1.0-x64.msi` : installe l'application avec ses raccourcis.

Ils ne sont pas signés : Windows SmartScreen peut afficher un avertissement.

## Import par lien

Collez un lien (YouTube, SoundCloud et les autres sites pris en charge par yt-dlp, ou un fichier audio/vidéo direct) puis cliquez sur « Convertir » : l'audio est chargé dans le mixeur, prêt à être modifié et exporté. N'utilisez que des contenus que vous avez le droit de télécharger ; les conditions d'utilisation de certains sites l'interdisent.

Les sites changent souvent. Si les liens cessent de fonctionner, mettez à jour la version de `yt-dlp` dans `requirements.txt` puis recompilez.

## Utilisation

| Effet | Réglage |
|---|---|
| Normal | réinitialise tout |
| Slowed / Ultra Slowed | 0,85× / 0,70× (pitch lié à la vitesse) |
| Sped Up / Ultra Sped Up | 1,20× / 1,35× |
| Vitesse / pitch | réglage libre de 0,50× à 1,60× |
| Réverb | intensité 0 à 100 % |
| Bass Boost | 0 à +15 dB sous environ 110 Hz |

Raccourcis : `Espace` lecture/pause, `Ctrl+O` importer, `Ctrl+E` exporter.

## Compiler

Prérequis : Python 3.12 (lanceur `py`), SDK .NET 6 ou plus récent, connexion Internet au premier lancement.

```powershell
.\build.bat
```

Le script installe les dépendances, lance les tests, génère l'icône, compile et teste les binaires, puis crée dans `dist\` :

- `SlowReverbStudio-1.1.0-portable.exe`
- `SlowReverbStudio-1.1.0-x64.msi`

Si le dossier du projet a un chemin très long, indiquez un dossier de travail court : `.\build.bat -WorkDir C:\srs-build`.

## Lancer depuis les sources

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python src\main.py
```

## Structure

| Fichier | Rôle |
|---|---|
| `src/main.py` | point d'entrée |
| `src/studio/dsp.py` | rééchantillonnage, réverb, basses, limiteur |
| `src/studio/media.py` | décodage et encodage avec FFmpeg |
| `src/studio/web.py` | import par lien avec yt-dlp |
| `src/studio/player.py` | lecture en temps réel |
| `src/studio/window.py`, `widgets.py`, `style.py` | interface |
| `assets/make_icon.py` | génération de l'icône |
| `installer/Product.wxs`, `License.rtf` | installateur WiX 5 |
| `tests/test_audio.py` | tests audio |

La prévisualisation et l'export utilisent le même moteur : le fichier exporté correspond à ce que vous entendez.

## Licences

Pedalboard et le build FFmpeg inclus sont sous GPL v3 : si vous redistribuez l'application, fournissez aussi son code source sous GPL v3. Les binaires ne sont pas signés, Windows SmartScreen peut donc afficher un avertissement.
