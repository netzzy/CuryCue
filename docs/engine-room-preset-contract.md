# CuryCue Engine Room Preset Contract

Status: experimental. The Engine Room ships disabled (`Slotcount = 0`); this
contract applies to presets that opt into the shared TouchEngine slot pool.
See `ADR/0022-shared-engine-room-for-content-presets.md` for the decision and
`docs/engine-preset-adaptation.md` for the practical migration runbook.

## Direction

The mixer and CuryCue keep seeing a normal content preset.

```text
/project1/Content/<Preset>           outer ContentPreset
  <Preset>                            editable source, same name as outer
  <fade/output chain> -> <OUT_NAME>   existing output route
```

In engine mode, the engine-room slot output returns to the outer preset first.
The outer preset then feeds the existing fade and final output route. The mixer
does not know which engine slot is rendering the picture.

Visible patch rule: do not add another same-name wrapper layer. The inner
source looks like a normal preset source. Switching between native and engine
mode is a small output-commutation change before the existing fade/output path.

Outer output names come from `/project1/Content/PresetsRoutingTable`. For each
TOP output listed there, the engine-room gate is named:

```text
<OUT_NAME>_SELECT
```

For the default projector route:

```text
native: <Preset>/<Preset>/<declared local output> -> PROJ1_OUT_SELECT -> fade -> PROJ1_OUT
engine: engine-room slot output                   -> PROJ1_OUT_SELECT -> fade -> PROJ1_OUT
```

## Authoring Shape

The editable source of truth stays in the inner same-name content COMP:

```text
/project1/Content/<Preset>/<Preset>
```

Do not move the source network into a wrapper child and do not replace the
inner same-name source with a thin wrapper. If a helper is needed, keep it
around the outer output switch, not in place of the source network.

The outer preset exposes a small `EngineRoom` authoring page.

Canonical service parameters:

- `Enginecapable`: whether the preset may use EngineRoom
- `Rendermode`: `native` / `engine_room`
- `Enginetoxpath`: resolved tox path
- `Enginesubcomp`: optional host sub-component selector
- `Saveenginetox`: save pulse
- `Enginestate`: read-only runtime status
- `Engineslot`: read-only assigned slot
- `Enginesavestatus`: read-only save result
- `Engineiowarnings`: read-only contract warnings

`EngineRoomBuilder.SetupPreset()` owns these parameters. Do not create or edit
the service page by hand during migration except for user-facing mode choices.

There is no persistent `Mainoutput` parameter and no `Playbackprofile`
parameter. TOP output lane names come from `ENGINE_IO` and must match the
outer `PresetsRoutingTable` route names. Timeline/player capability is declared
by `ENGINE_IO` rows such as `timeline chop in 0 rx_timeline src_Timeline` and
`status chop out 0 out_Status`; authoring helpers may use a one-shot setup
argument to create those rows.

The shared `EngineRoom` COMP owns the host pool size. `Slotcount` is the
desired slot count and `Applyslotcount` applies it. Applying a larger number
creates missing `slotXX` hosts; applying a smaller number must not
automatically delete existing hosts, because they may be loaded or still
referenced by active presets. The distribution default is `Slotcount = 0`: no
TouchEngine process spawns until an operator opts in.

Engine tox location:

```text
TOX/engine_presets/<Preset>.tox
```

## Export Rule

`SaveEngineTox` exports the inner source COMP only.

Before saving, the exporter temporarily makes the inner source cookable. After
saving, if `Rendermode == engine_room`, the inner source is parked:

```text
<Preset>/<Preset>.allowCooking = False
```

This avoids black TouchEngine output caused by saving a disabled top-level
source.

## Validation Rule (Boundary Scan)

The export validator has exactly one reference criterion, and it is
structural, not name-based:

> A reference inside the engine source may point anywhere INSIDE the source
> subtree, and must never escape above it.

What the validator checks before every save:

- `ENGINE_IO` integrity: known headers, valid `kind`/`dir`, no duplicate lane
  names, every `local_op` exists inside the source.
- TOP output lane names match `PresetsRoutingTable` outputs (error). A lane
  whose op is missing on the outer preset is a warning: the engine output will
  not reach the composite.
- Reference escapes, scanned mode-aware over every parameter and standalone
  text/table DAT inside the source:
  - expression mode scans the expression, bind mode scans the bind expression,
    export mode checks the exporting operator's path;
  - constant OP-reference parameters are resolved by TD itself and checked for
    subtree membership;
  - absolute paths, `../` climbs past the source root, `parent(N)` calls that
    step above the source, and `parent.<Shortcut>` references that resolve
    outside the source are errors.

What is explicitly legal:

- any node name — names are the preset author's business;
- references into TD system trees (`/sys`, `/ui`, `/local`) and descendants of
  system clones (e.g. the standard local time network) — these exist in every
  TD process, including TouchEngine;
- references that resolve to nothing — they are equally dead in both
  processes, so they are not an engine-portability problem;
- `File`/`Folder` parameters — file paths resolve against the project folder,
  which both processes share.

Do not classify a parameter expression as broken until its data path has been
traced. Native/source validation must run with the source cookable: a parked
source (`allowCooking = False`) reports false parameter errors because local
CHOP channels are not cooking.

Engine-mode validation must use the normal activation path. Do not validate by
directly assigning `Armed = True`; `Armed` can be bound or controlled by the
cue/UI layer.

## Frozen Settings

Some user-facing settings may stay on the outer preset for authoring
convenience, but the exported tox must not read them from the outer preset.

The outer preset may own an `ENGINE_SETTINGS` DAT with these columns:

```text
name source_par target_par kind required
```

- `name`: stable setting id
- `source_par`: custom parameter on the outer preset
- `target_par`: custom parameter on the inner same-name source
- `kind`: `file`, `str`, `float`, `int`, or `toggle`
- `required`: `1` means export must fail if the value cannot be copied

`EngineRoomBuilder` syncs these settings from outer preset to inner source
during setup, on outer parameter change, and immediately before
`SaveEngineTox`. The inner value is stored as a plain constant, never as an
expression pointing back to the outer preset.

Standard player setting:

```text
file  File   File   file   1
```

Media files are not embedded into the tox; the saved tox stores a
project-relative path string such as `SOURCE_VIDEO/countdown.mp4`.

## Boundary Rule

The inner source must not fetch show data from outside by itself.

All outside data enters through the tox root as either:

- top-level custom parameters for scalar/config values (resolution, speed,
  file paths, modes, numeric controls)
- named input OPs for live streams (TOPs, masks, audio, CHOP control streams)

Render logic inside `/project1/Content/<Preset>/<Preset>` may read only:

- local children inside the inner source
- true custom parameters on the inner source/tox root
- declared receiver nodes from `ENGINE_IO`

Scalar parameters migrated from the outer preset live in a local baseCOMP
named `ENGINE_PARAMS` inside the inner source. Render logic reads
`op('ENGINE_PARAMS').par.<Name>`. Do not put live stream values in
`ENGINE_PARAMS`: a live stream stays on its declared receiver path.

Shared Memory and Spout names are runtime transport details, not authored
constants. The preset declares stream roles in `ENGINE_IO`; `EngineIoClass`
and the host assign matching runtime names from the route prefix. Never
hardcode shared-memory channel names by hand.

For input rows, `source_op` is a setup default and validator hint only. The
builder connects `source_op` when a `tx_<name>` transmitter is first created
or has no input, but existing `tx_*` input wires are user-owned and survive
native/engine route changes. A user can replace `tx_control` with any matching
CHOP stream; route updates may rename the shared-memory channel, but never
reconnect the transmitter back to its setup default.

Timeline input is profile-specific, not universal:

```text
timeline chop in 0 rx_timeline src_Timeline
```

- `src_Timeline` lives on the outer preset
- `rx_timeline` lives inside the same-name inner source and exported tox
- `EngineIoClass` assigns the runtime shared-memory name for both ends

Inside the tox, `rx_timeline` feeds the local timeline command chain (for the
demo player it drives `AnimationTimeControl` play, speed, seek, and reset).

## Output Contract

`ENGINE_IO` output rows describe what the tox can render. They do not decide
where the outer preset sends that data in the show patch.

Required case for the projector picture:

- one required TOP output row
- the lane name in `ENGINE_IO.name` must match a real TOP lane from
  `PresetsRoutingTable`, for example `PROJ1_OUT top out 1 <local op>`

That row means: "for the outer `PROJ1_OUT` route, read this local op from the
loaded tox." `ENGINE_IO.local_op` is the tox-local output OP and may have any
name; setup resolves it structurally from the source's TOP output connector
when the table is created.

Outer routing remains owned by `PresetsRoutingTable`. The selector
(`<OUT_NAME>_SELECT`) is the only part the engine-room manager changes. The
chain after it belongs to normal preset routing. At runtime the room follows
the preset's declared `ENGINE_IO` TOP/out lanes; routing outputs the preset
does not declare are reported in `Engineiowarnings`, not treated as failures.

Timeline-driven presets also expose a CHOP status output:

```text
status chop out 0 out_Status
```

If this row exists, `out_Status` must exist in the exported inner source.
Status channels:

```text
ready frame seconds duration start end rate play speed loop error
```

The content-bar reads the active renderer's status: inner source in native
mode, assigned slot in engine mode. Panel UI stays in the main process.

Engine `component_loaded` is not enough. The manager also verifies that a
usable TOP output is present and connected to the preset output gate; if not,
the preset state is `no_output` and the gate stays on black.

## Engine Host Runtime

The shared slot loads a small persistent host tox
(`TOX/engine_hosts/EngineHost.v0.tox`) first. The host stays loaded while the
project runs and loads/clears heavier preset tox files internally, avoiding
the full Engine COMP component-load cost on every preset activation.

Startup contract:

1. the slot Engine COMP loads the host tox directly
2. `assetpaths = toe`, `readywhen = loaded`, `oncompcreate = initialize`
3. `startoninit = true`, `play = true`
4. wait until `engine_running == 1` and `component_loaded == 1`
5. send the preset tox path to the host and increment a numeric load request

Do not pulse `initialize`, `launch`, and `start` together while also changing
`file`: that can leave TouchEngine stuck in `engine_launching` without an
operator error.

Custom pulse parameters are not reliable command transport into TouchEngine.
Use numeric command counters (`Loadrequest`, `Clearrequest`, `Resetrequest`,
`Openwindowrequest`) and treat value changes as commands inside the host. When
a host starts while a request counter is already non-zero, it processes that
pending command once after initialization.

The host is a generic loader/router: the loaded tox must contain an
`ENGINE_CONTRACT` table (written automatically by `SaveEngineTox`), and every
live input stream is received by a local receiver declared there. The host
assigns receiver names from `Routeprefix`; it has no preset-specific
passthrough nodes and no hardcoded channel names. An `ENGINE_CONTRACT` with no
input rows is valid for output-only toxes. Missing required receivers fail
load with an explicit input status; missing optional receivers are diagnostics
only.

Exported tox files save declared input receivers parked (`active = False`).
The host or `EngineIoClass` turns receivers back on only after assigning the
current runtime name, which avoids stale default shared-memory names.

Do not store slot ownership or route state only on the Engine COMP — loading
may clear operator storage. The EngineRoom manager owns slot state; slot
storage is a mirrored/debug copy.

Custom parameters are one-way into TouchEngine. Engine-internal status must
come back through DAT/CHOP outputs or Engine COMP Info CHOPs, never by writing
to a top-level custom parameter.

## Runtime Diagnostics

Every engine host tox includes internal diagnostics: an `errorDAT` and a small
status output exposing the loaded tox path, load state, recent errors, and
whether a preset output was found and routed. Do not rely on the main-process
Textport: many TouchEngine load failures surface only as Engine COMP state
changes.

## Playback Classes

Class A: realtime generative.

- the engine tox may own its local clock
- the manager sends play/reset/speed-like commands if needed
- deterministic frame seek is not guaranteed

Class B: timeline driven.

- the tox must accept explicit timeline data through its declared
  `rx_timeline` receiver
- required channels: `frame`, `seconds`, `duration`, `start`, `end`, `rate`,
  `play`, `speed`, `loop`, `seek_request`, `seek_frame`, `reset_request`,
  `armed`, `activefade`
- seeking to a frame should produce a repeatable state

Do not keep a heavy native timeline alive in the outer preset only to mirror a
realtime-generative engine tox.

## Widget Data Contract

Panel widgets and content-bar UI stay in the main TouchDesigner process. An
engine-ready source must not read panel state, rollover state, keyboard state,
or content-bar internals directly.

Native and engine modes receive the same meaning: native mode may drive the
inner source directly; engine mode sends the same commands through the
declared timeline/control receivers; the UI reads status from the status
output.

Live player controls from the shared params stream (such as `PlayerSpeed`)
enter through `control chop in 1 rx_control src_Params`. Do not copy live
streams through `ENGINE_SETTINGS`.

Content-system rows show the current render route without controlling it:
`NAT` for native mode, `TEG <slot number>` for TouchEngine mode.

Rare engine-side utility panels may be exposed through an explicit `windowCOMP`
named `ENGINE_WINDOW` inside the same-name inner source (opt-in debug/control
window). It owns its own settings (`winop`, `title`, `winw`, `winh`), must use
`justifyoffsetto = primarydisplay` and `vsyncmode = disabled`.
`SetupPreset()` mirrors window metadata to read-only outer parameters
(`Hasenginewindow`, `Enginewindowtarget`, `Enginewindowtitle`, `Enginewindoww`,
`Enginewindowh`); the content row shows a `WIN` indicator and the open command
travels as the `Openwindowrequest` counter. Slot Engine COMPs run with
`allowui = on`; EngineRoom does not force the slot `clock` mode.

## Feedback Reset

If the source contains any feedback loop, it must expose:

- top-level custom pulse: `Resetfeedbacks`
- an `engine_oncreate` Execute DAT that pulses every internal `feedbackTOP`
- a parameter execute callback for `Resetfeedbacks` (or equivalent)

At reset time, find feedback TOPs inside the current source and pulse their
reset parameters — never depend on saved absolute paths. The engine-room
manager pulses `Resetfeedbacks` when a slot is assigned and when the outer
preset enters armed/active playback.

## Slot Failure

If `Rendermode == engine_room` and no slot is available, the preset is treated
as not rendered by the engine room. Do not silently wake the heavy native
source: silent fallback would hide overload during rehearsal and reintroduce
the main-thread stutter this system exists to avoid.

Slot release clears the currently loaded preset inside the persistent host and
marks the slot free. It does not unload or quit the TouchEngine host process
during normal idle. Idle performance is controlled on the preset IO side:
inactive engine-capable presets keep their `tx_*` transmitters disabled; the
active engine preset enables only its own route prefix.

## Validation Checklist

For each engine-ready preset:

- inner source runs natively through the normal preset output route
- exported tox root exposes its declared inputs, custom parameters, and output
- every `ENGINE_IO.local_op` exists inside the inner source before
  `SaveEngineTox`
- the boundary scan passes: no reference escapes above the source
- frozen settings from `ENGINE_SETTINGS` are copied to inner source constants
- feedback reset works on load and on `Resetfeedbacks` (when feedback exists)
- side-panel timeline uses the outer command/status layer
- timeline-driven presets expose `timeline chop in 0 rx_timeline src_Timeline`
  and `status chop out 0 out_Status` emitting the standard status channels
- engine-room output returns to the outer preset selector named
  `<OUT_NAME>_SELECT` before the existing fade/output chain
- no slot available means an explicit unavailable state, not hidden native wake
