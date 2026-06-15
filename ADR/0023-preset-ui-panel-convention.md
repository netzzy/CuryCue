# ADR 0023: Preset UI Panel Convention

Status: Accepted

## Context

Before Engine Room, preset UI widgets lived inside the same-name inner content
COMP. `ContentSystemBarV2` embedded that inner panel directly in the show side
UI.

Engine Room changes that assumption. In engine mode the inner content COMP is
the source exported into a tox and is parked in the main process
(`allowCooking = False`). Panel widgets inside it are therefore either dead on
the host side or would have to cross the TouchEngine boundary as panel state,
which is not part of the engine transport contract.

## Decision

Introduce an optional outer-preset child named `PRESET_UI`:

```text
/project1/Content/<Preset>/PRESET_UI
```

It is a sibling of the inner same-name content COMP, not a child of the
exported source. The canonical shape, created by the builder, is a
`containerCOMP` with tag `preset_ui` and never tag `content`.

`ContentSystemBarV2` resolves the side-panel widget source as:

1. `PRESET_UI`, when present and panel-capable. The bar checks only panel
   capability (`isPanel`), so any panel COMP works; the `containerCOMP` shape
   is enforced by `CreatePresetUi()`, not by the bar.
2. The inner same-name content COMP, for backward compatibility (also when
   `PRESET_UI` exists but is not panel-capable).

The preset source, timeline, waveform, engine tox export, and output routing
remain based on the inner same-name content COMP. `PRESET_UI` is host UI only.

`PRESET_UI.allowCooking` follows outer `Armed` in both native and engine modes.
In engine mode the inner source remains parked in the host process while
`PRESET_UI` can keep cooking host-side controls.

`EngineRoomBuilder.SetupPreset()` adds a `Create Preset UI` pulse on the
EngineRoom page. The pulse creates a bare `PRESET_UI` container idempotently,
uses the Nebula-style canonical layout (`nodeX=-1175`, `nodeY=75`,
`nodeWidth=241`, `nodeHeight=107`) and panel size (`w=960`, `h=300`), colors it
cyan-blue, and leaves all widget/control wiring to the preset author.

## Consequences

Preset authors can keep UI next to the preset without putting host widgets in
the exported engine tox. UI controls should write to outer preset custom
parameters; CHOP/DAT/TOP lanes carry their values into the engine source when
needed.

The existing `Copycustomparup()` workflow can recreate outer custom parameters.
For auto-synced controls, the source of truth remains the inner content or
`contentPreset_iPar`, lifted to the outer preset. Manual outer-only custom
parameters are allowed but can be overwritten by the existing sync workflow.

Side-panel updates stay inside the coalesced `ContentSystemBarV2` update path
from ADR 0021. No cue-frame operator creation or per-frame panel discovery is
introduced.

## Verification

- Run `EngineRoomBuilder.SetupPreset()` on an engine-capable preset and confirm
  the `Create Preset UI` pulse appears on the EngineRoom page.
- Pulse it once and confirm `/project1/Content/<Preset>/PRESET_UI` is created
  as a `containerCOMP`, has tag `preset_ui`, lacks tag `content`, has non-zero
  `960x300` panel size, and is not inside the inner source.
- Confirm `ContentUIModel.panel_path` points to `PRESET_UI` when present and to
  the inner same-name content COMP when absent.
- Confirm timeline and waveform paths still resolve from the inner content.
- Arm/disarm the preset in native and engine modes and confirm only
  `PRESET_UI.allowCooking` follows outer `Armed` while the engine-mode inner
  source remains parked.
- Save an engine tox and confirm `PRESET_UI` is not present in the saved source.
