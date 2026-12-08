# Compatibility

## Reference target

| Component | Value |
|---|---|
| Game | Xenoblade Chronicles: Definitive Edition |
| Title ID | `0100FF500E34A000` |
| Version | `1.1.2` (`196608`) |
| Program Build ID | `92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907` |
| Emulator | Eden Nightly `a792d808f4-master` (2026-12-07) |
| GPU | NVIDIA RTX 2080 SUPER, Vulkan |
| OS | Windows x64 |

## Required baseline checks

Eden must load the update Program ExeFS, not the base v0 Program. Before
enabling the runtime, the Eden log should contain:

```text
ExeFS: Update ... applied successfully
HasNSOPatch: ... build_id=92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907, name=main
```

If the log instead shows `2E071B4562D6656BA316306D9401698DA5E68DE7` for
`main`, Eden is still using the base v0 image. The runtime's fail-safe will
refuse to hook, which is intentional.

## Title key note

Eden's `title.keys` expects the **ticket-encrypted** title key and decrypts it
with the titlekek. Do not store the already-decrypted key there. Use the value
from your own legally dumped ticket. No keys are distributed.

## Known limitations

- NPC draw distance / pop-in is not solved.
- Vegetation and environment LOD are research-stage.
- Opening cinematic was observed at 60 FPS in one reference test; the intended
  movie/cutscene 30 FPS policy needs dedicated validation.
- Full main campaign and Future Connected validation is incomplete.
- Older Eden releases were not tested.
- The upstream v0.1.0 binary is not byte-identical to a current source rebuild.

## Not compatible by default

- Static 60 FPS `.pchtxt` alongside the runtime timing module
- Xenomods or another `subsdk9` replacing module
- Game versions other than 1.1.2
- Switch 2 Edition / 2.0.0 offsets
