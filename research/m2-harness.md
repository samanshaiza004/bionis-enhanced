# M2 in-game test harness

The M2 work needs repeatable in-game observations without a physical controller
and without changing the release runtime. Eden's built-in TAS playback engine is
enough for that.

## Why TAS instead of a virtual controller

- No kernel driver (ViGEm) is required.
- The script is plain text and easy to keep out of release artifacts.
- Input is frame-based, so captures and comparisons are repeatable.
- TAS drives Player 1 only; the physical controller still works when TAS is
  stopped.

## Enable TAS

Close Eden first. In `qt-config.ini` (global section):

```ini
tas_enable\default=false
tas_enable=true
tas_directory=C:/Users/<user>/AppData/Roaming/eden/tas
```

Eden reads the setting at startup. `tas_directory` is already present on a
normal install.

## Script format

Player 1 reads `script0-1.txt`. Each line is:

```text
<frame> <buttons> <left_x;left_y> <right_x;right_y>
```

- `frame` is the absolute frame number. Missing frames are filled with neutral
  input.
- `buttons` is a semicolon-separated list: `KEY_A`, `KEY_B`, `KEY_X`, `KEY_Y`,
  `KEY_DUP`, `KEY_DDOWN`, `KEY_DLEFT`, `KEY_DRIGHT`, `KEY_PLUS`, `KEY_MINUS`,
  `KEY_L`, `KEY_R`, `KEY_ZL`, `KEY_ZR`, `KEY_LSTICK`, `KEY_RSTICK`.
- Axes are raw signed 16-bit values, `-32767` to `32767`. Use `0;0` for neutral.
- At 60 FPS, 60 frames is about one second.

Example: wait one second, then press A for five frames.

```text
0 NONE 0;0 0;0
60 KEY_A 0;0 0;0
61 KEY_A 0;0 0;0
62 KEY_A 0;0 0;0
63 KEY_A 0;0 0;0
64 KEY_A 0;0 0;0
65 NONE 0;0 0;0
```

Example: walk forward for two seconds.

```text
0 NONE 0;0 0;0
30 NONE 0;32767 0;0
...
149 NONE 0;32767 0;0
150 NONE 0;0 0;0
```

The loader fills every frame in a range with neutral input, so a sustained hold
needs one line per frame. A long hold can be generated with a small loop; do not
put a single line at frame 30 and another at frame 150.

## Controls

| Hotkey | Action |
| --- | --- |
| `Ctrl+F5` | Start/stop playback |
| `Ctrl+F6` | Reset and reload the script |
| `Ctrl+F7` | Record |

Send the hotkey to the focused Eden window. If `Ctrl+F5` does nothing, focus the
Eden window first; the status bar shows `TAS state: Idle/Running <frame>/<total>`.

## Capture

Window screenshot:

```powershell
Add-Type -AssemblyName System.Drawing
# Find Eden's MainWindowHandle, call GetWindowRect, then CopyFromScreen
```

Game-area recording with `ffmpeg` (the 1280x720 render area is centered in the
window; adjust the offsets after moving the window):

```powershell
ffmpeg -y -f gdigrab -framerate 60 -offset_x 342 -offset_y 345 `
  -video_size 1280x720 -i desktop -t 13 `
  -c:v libx264 -preset ultrafast -crf 20 sweep.mp4
```

Contact sheet:

```powershell
ffmpeg -y -i sweep.mp4 -vf "fps=4,scale=320:-1,tile=4x7" `
  -frames:v 1 sweep-contact.png
```

Keep recordings and extracted game data under the gitignored `work/` tree. Do
not commit game video, saves, extracted assets, or ROM-derived data.

## Baseline procedure

1. Start Eden with the release runtime.
2. Load the town save manually or with a TAS navigation script.
3. Confirm the status bar reads 60 FPS and the runtime logs the timing hooks.
4. Record a short camera sweep or walk with NPCs in frame.
5. Inspect the contact sheet for vanished NPCs, late reappearances, or
   distance-based pop-in.
6. Stop TAS and set `tas_enable=false` when finished.

## Observed baseline (2026-12-09)

- Chapter One Colony 9 save, Commercial District, in-game time 06:43-10:08.
- Release runtime: 60-61 FPS, timing hooks installed, no fatal exception.
- Shopkeeper and a distant resident were visible and stayed anchored to their
  world positions through a full camera sweep.
- No obvious pop-in in the Commercial District at this time of day. A more
  populated area/time and a targeted distance test are still needed.

## Safety

- TAS is research tooling, not part of the released mod.
- Do not leave `tas_enable=true` in a user-facing configuration.
- Do not use TAS to change quests, schedules, aggro, or save state.
