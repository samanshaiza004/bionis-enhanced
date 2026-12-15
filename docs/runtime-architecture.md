# Runtime architecture

## Principle

Use one guest runtime module and avoid a general-purpose plugin framework unless
a second feature proves the need.

```text
Bionis Runtime (one subsdk9)
├── Timing        existing dynamic 30–60 implementation
├── Visibility    planned NPC / monster / foliage work
└── Presentation  future optional features
```

## Feature modules

Features are ordinary statically compiled units. Each owns:

- compatibility/Build ID or prologue checks
- initialization
- configuration
- diagnostics/logging
- safe refusal when prerequisites are not met

Do not add dynamically loaded plugins, a public SDK, a generalized event bus or
a scripting system for one or two features. Extract shared infrastructure only
after a second feature demonstrates the need.

## Hook ownership

- Only one module replaces `subsdk9`.
- Timing owns the existing `GetMeasuredDelta` and `SetVSync` hooks.
- Visibility research must not install hooks that overlap timing ownership.
- Every hook must be version-checked and independently removable.
- A failed feature must leave the game playable with stock behavior for that
  feature.

## Build and distribution

The combined runtime is distributed under **GPL-2.0-only**: the QoL source is
`Apache-2.0 OR MIT` and this project elects MIT, which is GPL-2.0-compatible
with exlaunch. The complete corresponding source ships in the release. New
compiled runtime features still need their own licence, guard and validation
review before they are compiled in.
