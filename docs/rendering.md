# Rendering

## Clear Rendering

Clear Rendering is a generated patch to the game's
`romfs/monolib/shader/lib_nx.ini`. The repository does not distribute the
original file or a full patched copy.

| Change | Reason |
|---|---|
| `AntiAliasing=off` | remove built-in post-process AA |
| `tmaa=off` | remove temporal accumulation blur |
| `tmaaNewUpScale=off` | remove TMAA temporal upscaling |
| `red_Auto=off` | disable dynamic resolution |
| `red_AtMinX/Y=1.0` | pin dynamic-resolution minimum to native |
| `ColReduction=off` | disable intermediate colour-buffer reduction |
| `TransReduction=off` | disable reduced-resolution transparency |
| `trans_red_sclX/Y=1.0` | full-resolution transparency |
| `shadowHalf=off` | full-resolution shadow path |
| `blur2=off` | remove second motion-blur pass |

Preserved: `tonemap`, `bloom`, `godray`, `lut`, `ssr`, `tssao`,
`shadowCloud`, `lightShaft`, `furBlur`, original lighting intensities, gamma,
toon shading, bloom coefficients and camera clip distances.

`blur=off` and `dof=off` were already present in the original configuration.

## Anisotropic filtering

AF is an Eden renderer setting, not a `lib_nx.ini` setting. The reference
preset requests 16×:

```toml
max_anisotropy = "5"
```

Eden's enum is `0=Automatic, 1=Default, 2=2x, 3=4x, 4=8x, 5=16x`.

## Eden enum names

Verified against Eden's settings definitions:

| Key | Value | Meaning |
|---|---:|---|
| `resolution_setup` | 3 | 1× |
| `resolution_setup` | 6 | 2× |
| `resolution_setup` | 9 | 4× |
| `scaling_filter` | 7 | Area |
| `scaling_filter` | 4 | Lanczos |
| `scaling_filter` | 6 | FSR |
| `anti_aliasing` | 0 | None |
| `anti_aliasing` | 2 | SMAA |

The reference preset uses 2× resolution, Area scaling, no AA and 16× AF. The
FSR sharpening slider is omitted because it is inactive for the Area filter.

## Not done

- No artificial sharpening is added.
- No AI texture replacement is part of the core preset.
- No frame generation.
- No dynamic-resolution forcing.
- No lighting/color grading redesign.

## LOD and draw distance

The exposed Xenoblade INIs do not contain a verified LOD, vegetation-density or
NPC draw-distance setting. `cam_far=80000.0` is a camera clip plane, not an LOD
control. See [../research/world-continuity.md](../research/world-continuity.md).
