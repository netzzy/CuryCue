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

`ENGINE_IO` on the outer preset is the single source of truth for the preset's
engine lanes. TOP output lane names must match `PresetsRoutingTable` outputs;
there is no separate main-output parameter. Export validation is structural:
references inside the source may point anywhere inside the source subtree and
must never escape above it (TD system trees `/sys`, `/ui`, `/local` and system
clones are legal). Node names are never validated.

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
- First-arm loading can race the cue fade. A later cue-engine integration must
  add a pending/ready/fade step, but this ADR establishes the readiness status
  needed for that work.
- Preset adaptation must keep rules generic: external scalar data becomes
  custom parameters, live streams become named inputs, and preset-specific
  discoveries become contract rules only when they generalize. See
  `docs/engine-room-preset-contract.md` and `docs/engine-preset-adaptation.md`.
