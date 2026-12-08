# Timing research

## Supported target

- XCDE v1.1.2, title ID `0100FF500E34A000`
- Program Build ID `92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907`

## The update-ExeFS failure

A reported startup crash was traced to Eden loading the **base v0 Program**
while still applying 1.1.2 RomFS data. The QoL hooks then targeted offsets that
belong to 1.1.2 but pointed at unrelated v0 code.

Cause: Eden's `title.keys` stores the **ticket-encrypted** title key and
decrypts it with the titlekek. Storing the already-decrypted key caused the
update Program ExeFS to fail to parse. Eden silently fell back to base v0.

Required log evidence:

```text
ExeFS: Update ... applied successfully
build_id=92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907, name=main
```

## Guarded hooks

The runtime verifies the first four instructions of:

- `GetMeasuredDelta` at `MAIN+0x006E7720`
- `SetVSync` at `MAIN+0x00683DF0`

If either does not match, no timing hooks are installed. The game runs
unmodified. Optional DRS/NVN hooks are disabled in the reference build and are
individually guarded when compiled in.

This fail-safe was tested deliberately against the base v0 Program: the module
logged a refusal and the game booted at stock timing without crashing.

## Validation boundary

Boot, menu, hook installation and fail-safe refusal are verified. The reference
playtest reports satisfactory combat/UI timing, transitions, audio sync,
save/load and frame pacing. A full campaign and Future Connected pass, plus
dedicated movie/cutscene 30 FPS validation, remain outstanding.
