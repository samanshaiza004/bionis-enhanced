# Clear Rendering

`patch.toml` is the exact replacement table for the user's own original
`romfs/monolib/shader/lib_nx.ini`.

The repository does not include the original INI or a complete patched copy.
Generate it with:

```bash
python tools/bionis.py generate \
  --source-ini /path/to/original/lib_nx.ini \
  --output /path/to/lib_nx.ini
```

The generator fails if any expected entry is missing or duplicated, so an
unrelated or wrong game version cannot silently produce a partial patch.

Do not add lighting, color-grading, camera-clip or toon-shading redesigns here.
Those are outside the Clear Rendering scope.
