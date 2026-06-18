# ADR 0022: Shared Engine Room for Content Presets

Status: Accepted (experimental feature, disabled by default)

Date: 2026-06-11

## Context

Heavy content presets can stall the main TouchDesigner process. Moving them
into TouchEngine isolates their cost, but a per-preset Engine COMP experiment
showed that one TouchEngine process per converted preset does not scale. The
number of TouchEngine instances must be small, explicit, and shared.

## Decision

Add a shared `/project1/Content/EngineRoom` that owns a configurable pool of
Engine COMPs (`Slotcount` + `Applyslotcount`, shipped as `0`). Engine-capable
presets request a slot when armed in `Rendermode = engine_room` and release it
when disarmed.

The editable preset source stays at:

```text
/project1/Content/<Preset>/<Preset>
```

The outer preset stays the routing boundary. Engine output returns to the
outer preset before its normal fade/output chain, so the mixer does not know
whether the picture is native or rendered by TouchEngine.

The engine-room switch is keyed by the real outer preset output names from
`/project1/Content/PresetsRoutingTable`. For a routing-table output such as
`PROJ1_OUT`, the outer preset owns a selector named `PROJ1_OUT_SELECT`. The
selector chooses native output or engine output, then the existing fade/output
chain continues unchanged.

`ENGINE_IN` and `ENGINE_OUT` on the outer preset are the single source of truth
for the preset's engine contract. `ENGINE_IN` declares named live inputs
(`name transmitter receiver kind required`); `ENGINE_OUT` declares exported
outputs (`route source_node kind required`). TOP output routes must match
`PresetsRoutingTable` outputs; protocol outputs such as `status` are declared
as non-TOP `ENGINE_OUT` rows. There is no separate main-output parameter.
Export validation is structural: references inside the source may point
anywhere inside the source subtree and must never escape above it (TD system
trees `/sys`, `/ui`, `/local` and system clones are legal). Node names are
never validated.

The old `native_source` / same-name thin-wrapper shape is historical context
only. New engine-room adaptation must not introduce that shape.

## Consequences

- A preset can be native-only, engine-capable/native, or engine-capable/engine
  room. The feature ships disabled: `Slotcount = 0`, all presets
  `Rendermode = native`, no TouchEngine process spawns.
- If no slot or tox is available, the output gate goes black and the preset
  exposes an explicit engine status. Heavy native source is not silently woken.
- Slot `wait` defaults to off. The main process should not block waiting for a
  slow TouchEngine frame; visible engine frame drops are preferable to stalling
  cue execution.
- Slot release clears the loaded preset inside the persistent host, but keeps
  the TouchEngine host process alive. Idle cost is controlled by disabling only
  inactive preset transmitters (`tx_*`), not by stopping the host.
- EngineRoom-managed IO nodes (`tx_*` / `rx_*`) are visually scaffolded only
  when first created. Later lifecycle sync must not rewrite author-edited
  network coordinates, and native-mode IO sync is transition-driven rather than
  a per-frame layout/route refresh.
- A load request means "load the preset tox from disk", not "reuse the existing
  `loaded_preset` if the path matches". Active `Save Engine Tox` invalidates the
  slot's tox file stamp and forces a clear plus fresh load so authored DAT
  changes, including `PRESET_INIT`, are visible without changing the tox path.
- Host commands stay lifecycle-neutral (`Loadrequest`, `Clearrequest`,
  `Resetrequest`). Preset internals such as feedback resets live inside the
  preset's own `PRESET_INIT` or local scripts, not in EngineRoom core API names.
- `Setup selected preset` guarantees a missing inner-source `PRESET_INIT` with
  empty `onActivate(context)` / `onRelease(context)` hooks, but does not
  overwrite existing author init code.
- First-arm loading can race the cue fade. A later cue-engine integration must
  add a pending/ready/fade step, but this ADR establishes the readiness status
  needed for that work.
- Preset adaptation must keep rules generic: all boundary data crosses through
  declared DAT, CHOP, or TOP lanes in `ENGINE_IN` / `ENGINE_OUT`. The old
  frozen outer-to-inner `ENGINE_SETTINGS` path is intentionally removed so it
  cannot compete with typed IO lanes. Preset-specific discoveries become
  contract rules only when they generalize. See
  `docs/engine-room-preset-contract.md` and `docs/engine-preset-adaptation.md`.
- Preset content must not cook before its declared input lanes carry data.
  The host parks the freshly loaded preset (`allowCooking = False` in the same
  script block as `loadTox`), watches generic host-level probes per lane, and
  unparks plus runs `onActivate` only when required lanes are ready (optional
  lanes get a grace window). While waiting the host reports
  `input_waiting:<lanes>` and keeps output lanes BLACK. This is a lifecycle
  guarantee of the core, not a preset duty: presets declare nothing beyond the
  existing `ENGINE_IN` rows, and a lane whose absence must block activation is
  simply marked `required = 1`. See "Input Readiness Barrier" in
  `docs/engine-room-preset-contract.md`.
- After activation, input liveness remains a diagnostic concern, not an output
  routing decision. Shared-memory receivers can keep stale samples after the
  sender disappears, so the host watchdog reports post-ready transport loss
  from receiver warnings (`input_lost:<lanes>`) while keeping the current output
  route alive. EngineRoom must surface that warning, but must not surprise the
  show by auto-clearing or blacking out a ready preset.
