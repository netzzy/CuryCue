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

- `Enginecapable`: read-only technical marker/safety gate showing that the
  preset has the EngineRoom scaffold installed
- `Rendermode`: `native` / `engine_room`
- `Enginetoxpath`: resolved tox path
- `Enginesubcomp`: optional host sub-component selector
- `Saveenginetox`: save pulse
- `Enginestate`: read-only runtime status
- `Engineslot`: read-only assigned slot
- `Enginesavestatus`: read-only save result
- `Engineiowarnings`: read-only contract warnings
- `Createpresetui`: creates the optional host-side `PRESET_UI` panel container

`EngineRoomBuilder.SetupPreset()` owns these parameters. Do not create or edit
the service page by hand during migration except for user-facing mode choices.

There is no persistent `Mainoutput` parameter and no `Playbackprofile`
parameter. TOP output route names come from `ENGINE_OUT` and must match the
outer `PresetsRoutingTable` route names.

Generic typed inputs: a line into a preset is just a TD-typed channel — CHOP,
TOP, or DAT — and the scaffolding does not care what the data "means". The
preset EngineRoom page has one button per type ("Add CHOP input" / "Add TOP
input" / "Add DAT input"). Each adds an additive `ENGINE_IN` row and the
generic `EngineIoClass.EnsureOps()` builds the pair eagerly.

`ENGINE_IN` columns are `name transmitter receiver kind required`. Both endpoint
node names are stored explicitly (no hidden naming convention): `transmitter`
is the outer node, `receiver` is the inner node.

```text
name  transmitter  receiver  kind  required
chop  tx_chop      rx_chop   chop  0         ->  outer tx_chop (sharedmemoutCHOP)  + inner rx_chop (sharedmeminCHOP)
top   tx_top       rx_top    top   0         ->  outer tx_top  (syphonspoutoutTOP) + inner rx_top  (syphonspoutinTOP)
dat   tx_dat       rx_dat    dat   0         ->  outer tx_dat  (nullDAT)           + inner rx_dat  (selectDAT -> ../tx_dat)
```

The user wires their own data into the `transmitter` (`tx_<type>`). Names are
the type, never an invented semantic like "control". Add as many as needed
with distinct names.

`ENGINE_OUT` columns are `route source_node kind required`. TOP routes are the
external compositor identities from `PresetsRoutingTable`; `source_node` is the
inner render/status node that the exported tox exposes.

`EngineRoomBuilder.SetupPreset()` creates missing TOP `ENGINE_OUT` rows for
every routed outer output the preset actually has, but it does not overwrite
existing rows. Source inference is route-aware: first use an inner TOP with the
same name as the route (`LED_OUT -> LED_OUT`); only the default projector route
may fall back to the inner main/source TOP (`PROJ1_OUT -> PROJ_OUT`). The
explicit `Add Output Lane` button recalculates and upserts the selected route.

`timeline` and `status` are NOT raw typed lines — they are named protocol rows
(`timeline tx_timeline rx_timeline chop 0` in `ENGINE_IN`, `status out_Status
chop 0` in `ENGINE_OUT`) added by the timeline profile, which carries its own
command/status chain. Authoring helpers add all rows explicitly and never infer
them from preset names or content type.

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

- `ENGINE_IN` integrity: known headers, valid `kind`, no duplicate input names,
  every input `receiver` exists inside the source, and required transmitters
  have a compatible upstream wire.
- `ENGINE_OUT` integrity: known headers, valid `kind`, no duplicate routes, and
  every `source_node` exists inside the source with the expected family.
- TOP output lane names match `PresetsRoutingTable` outputs (error). A lane
  whose op is missing on the outer preset is a warning: the engine output will
  not reach the composite.
- Reference escapes, scanned mode-aware over every parameter and standalone
  table DAT reference cells inside the source:
  - expression mode scans the expression, bind mode scans the bind expression,
    export mode checks the exporting operator's path;
  - constant OP-reference parameters are resolved by TD itself and checked for
    subtree membership;
  - standalone `tableDAT` cells are scanned only when they are short single
    reference tokens, never as free-form script/shader text;
  - absolute paths, `../` climbs past the source root, `parent(N)` calls that
    step above the source, and `parent.<Shortcut>` references that resolve
    outside the source are errors.

When validation fails, the preset gets an `ENGINE_VALIDATION` table next to
`ENGINE_IN`/`ENGINE_OUT`. It groups rows as `problem | op | where | reference`, while
`Enginesavestatus`, `ui.status`, and the textport show only a short summary
with issue and warning counts. On success, any existing validation table is
cleared back to its header.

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

## Boundary Rule

The inner source must not fetch show data from outside by itself.

All outside data enters through declared OP lanes:

- `ENGINE_IN` CHOP rows for numeric controls, toggles, speed, timeline, audio,
  and other channel data
- `ENGINE_IN` DAT rows for file paths, string arguments, tables, and other
  structured config
- `ENGINE_IN` TOP rows for imagery, masks, and texture streams

Render logic inside `/project1/Content/<Preset>/<Preset>` may read only:

- local children inside the inner source
- declared receiver nodes from `ENGINE_IN`

Do not create outer-to-inner settings tables. Use explicit DAT/CHOP/TOP
receivers instead.

Shared Memory and Spout names are runtime transport details, not authored
constants. The preset declares stream roles in `ENGINE_IN`; `EngineIoClass`
and the host assign matching runtime names from the route prefix. Never
hardcode shared-memory channel names by hand.

Input wiring is fully user-owned. `ENGINE_IN` names both endpoints explicitly —
`transmitter` (`tx_<name>`, outer) and `receiver` (`rx_<name>`, inner) — created
empty by `EngineIoClass.EnsureOps()`. The user wires their own stream into the
transmitter, and route changes (native/engine) only rename the shared-memory
channel on both
ends — they never touch the user's input wire. The one builder-generated source
is the timeline (`AddTimelineProfile` wires `src_Timeline -> tx_timeline`
explicitly).

DAT inputs use a per-slot `selectDAT -> convertDAT(how=table)` bridge before
the Engine COMP DAT connector. When a slot is released or reused for a preset
that does not declare a DAT input, the bridge output is disconnected from the
Engine COMP; feeding an undeclared Engine COMP input with `EMPTY_TX_DAT` is
not enough. `inputConnectors[*].inOP` on an Engine COMP describes the published
input OP inside the loaded host, so stale external wires must be verified via
connector connections, `slot.inputs`, and the bridge's outputs.

If a released slot still reports a TouchEngine `Cook dependency loop` after
its owner, tox path, route prefix, and DAT bridge have been cleared, the room
may unload and reinitialize that one slot host as a recovery fallback. Normal
slot releases keep the shared Engine process alive.

DAT inputs use the same authored shape, but not shared memory. The outer preset
owns `tx_dat` (a `nullDAT`), and the exported source owns `rx_dat` as a
`selectDAT` targeting `../tx_dat`:

```text
dat tx_dat rx_dat dat 0
```

The user wires any DAT into `tx_dat`. In native
mode `rx_dat` reads
the outer `tx_dat` directly. In engine mode the room creates a per-slot bridge
inside `EngineRoom`:

```text
<slot>_tx_dat_SELECT -> <slot>_tx_dat_CONVERT -> <slot> input tx_dat
```

The `selectDAT` points at the current preset's `tx_dat`, and the `convertDAT`
uses `how = table` to preserve table-shaped DATs. Do not wire an outer preset
DAT directly into an Engine COMP DAT input: in this TD build the connector may
appear but direct cross-network DAT wiring does not reliably attach.

On slot release, the per-slot DAT bridge is repointed to `EMPTY_TX_DAT` so the
Engine COMP input is fed an empty table. (A previous theory that leftover DAT
wires cause the timeline cook loop was wrong — see "Frame authority" below; the
`tx_dat` connector the room sees is the loaded host's own published input, not
an external wire.)

Timeline input is profile-specific, not universal:

```text
timeline tx_timeline rx_timeline chop 0
```

- `tx_timeline` (transmitter) lives on the outer preset, fed by `src_Timeline`
  which `AddTimelineProfile` wires explicitly
- `rx_timeline` (receiver) lives inside the same-name inner source and exported tox
- `EngineIoClass` assigns the runtime shared-memory name for both ends

Inside the tox, `rx_timeline` feeds the local timeline command chain. The
standard helper targets an `AnimationTimeControl` COMP inside the same-name
source; presets with a differently named time controller need a local adapter
or a renamed controller before export.

### Frame authority and timeline data flow (read before touching timeline code)

The timeline is a **feedback echo**, not a one-way command channel. Misreading
this caused a real bug (the scaffolding chased the echo and would freeze
playback). Authority and direction:

```text
engine local time self-advances (when play)            <-- FRAME ORIGIN
  -> out_Status (frame, play, ...)                      <-- source of truth
    -> room mirrors to <slot>_TIMELINE_STATUS
      -> EngineTimelineClass.TimelineValues() reads it back   (outer src_Timeline)
         + adds play = (armed or activefade>0 or play-override)
         + adds seek_request / reset_request counters
        -> src_Timeline -> tx_timeline -> rx_timeline -> back into the engine
```

Consequences that are NOT obvious from the wiring:

- **The frame originates in the engine.** A running `AnimationTimeControl`
  local time (`T/local/time`) advances from its own clock and is a cook-graph
  source. The engine reports that frame in `out_Status`.
- **`rx_timeline.frame` is the engine's own frame echoed back by the room.** It
  is informational, NOT a command. Never drive the engine's frame from it —
  that chases the echo and freezes self-advance.
- **`play` comes from arming**, not from the engine: `EngineTimelineClass`
  sets `play = 1` when the preset is `Armed` / `Activefade > 0` (or a manual
  `RequestPlay` override). Arming a preset is what makes the engine run.
- **Real host commands are counters:** `seek_request` / `reset_request` from
  `RequestSeek()` / `RequestReset()`. `applyTimeline` acts on a change in those
  counters (one-shot), and only those — not on the continuous frame echo.

### Why an isolated tox needs frame pinning (the cook loop)

Natively, `AnimationTimeControl`'s internal time follows the **project global
timeline** — an external root clock that keeps its internal
`frame -> T -> timeline1 -> merge1 -> frame` cycle acyclic. An isolated engine
tox has no global clock. So when the local time is **stopped** (`play = False`)
it derives its frame from the ATC chain itself → self-reference → TouchEngine
cook dependency loop.

Scaffolding rule (`EngineTimelineSourceCallbacks._pinLocalTimeFrame`, runs every
cook via `status_Timeline.onCook`):

- **playing** → leave the local time alone; a running time COMP is already an
  independent source, so no loop.
- **stopped** → pin a held constant frame (Start on first run). The constant is
  what breaks the cycle.
- **never** follow `rx_timeline.frame` (it is the echo). Explicit host control
  is the `seek_request` / `reset_request` path.

This is scaffolding behavior; the preset's own time/render nodes are never
modified (backward compatibility). "Always start at frame 0 and play" is
therefore: arm the preset (→ `play`), and reset to Start via `reset_request`
on arm or a `PRESET_INIT.onActivate` that sets the local time to `Start`.

## Output Contract

`ENGINE_OUT` rows describe what the tox can render. They do not decide
where the outer preset sends that data in the show patch.

Required case for the projector picture:

- one required TOP output row
- the `ENGINE_OUT.route` must match a real TOP lane from `PresetsRoutingTable`,
  for example `PROJ1_OUT <render node> top 1`

That row means: "for the outer `PROJ1_OUT` route, read this render node from the
loaded tox." The `source_node` column is the tox-local output OP and may have
any name; setup resolves it structurally from the source's TOP
output connector
when the table is created.

Outer routing remains owned by `PresetsRoutingTable`. The selector
(`<OUT_NAME>_SELECT`) is the only part the engine-room manager changes. The
chain after it belongs to normal preset routing. At runtime the room follows
the preset's declared `ENGINE_OUT` TOP lanes; routing outputs the preset
does not declare are reported in `Engineiowarnings`, not treated as failures.

Multiple TOP output lanes are supported end to end. For every declared lane
the host exposes a root `outTOP` named exactly like the lane, the room mirrors
it as `<slot>_<lane>` and connects the matching outer selector. Lane matching
is strict by name — an unmatched lane goes black, never another lane's
picture. Each extra TOP lane costs one texture transfer across the process
boundary per frame; declare only the lanes the preset actually feeds.

Timeline-driven presets also expose a CHOP status output:

```text
status out_Status chop 0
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

## Content init hook (same in native and engine)

Initialization is content, not scaffolding: an init sequence authored in the
preset must run **identically** in native and engine, so you can debug it in
native and trust it in engine. That is the whole point of supporting both modes.

The preset declares one `PRESET_INIT` textDAT at the root of the same-name
inner source (it exports with the tox). `Setup selected preset` creates a
no-op `PRESET_INIT` when it is missing, and leaves existing author code
untouched. The name is mode-neutral on purpose — it is the preset's init,
shared by native and engine, not an engine-only thing. It implements a single,
mode-agnostic pair of hooks:

```text
onActivate(context)   # fires on every activation (arm), native AND engine
onRelease(context)    # fires on every deactivation, native AND engine
```

`context` is a dict with at least `event` (`'activate'`/`'release'`) and `mode`
(`'native'`/`'engine'`). Author once; do not branch on `mode` unless you truly
must.

Where it runs:

- Native mode: the room runs the hook on the inner source in the **main
  process** (`EngineRoomClass.NativeActivationSync`, on arm/disarm transitions).
- Engine mode: the host runs the same module **inside TouchEngine**
  (`EngineHostClass._runContentInit`, on load / reset / clear).

Because the same module runs in two different processes, use **local refs
only** — no `/project1`, no outer-preset references (the boundary rule applies
exactly as for render logic). Reset feedbacks, rewind the local time, set play,
seed speed, etc., all from local ops.

Legacy per-mode names (`onEngineLoad` / `onEngineReset` / `onEngineReuse` /
`onNativeLoad`) are still called as a fallback for older presets, but new
presets use only `onActivate` / `onRelease`.

Example — always start at frame 50, playing:

```python
def onActivate(context):
	t = me.parent().op('AnimationTimeControl/T/local/time')
	t.frame = 50
	me.parent().store('engine_timeline_hold_frame', 50)  # so a pause holds 50
	t.par.play = True
	return
```

Live (non-init) control from a cue/UI script still goes through the outer
preset's `EngineTimelineClass` (`RequestPlay` / `RequestReset` / `RequestSeek` /
`TogglePlay`) — that runs in the main process and is independent of mode.

## Engine Host Runtime

The shared slot loads a small persistent host tox
(`TOX/engine_hosts/EngineHost.v0.tox`) first. The host stays loaded while the
project runs and loads/clears heavier preset tox files internally, avoiding
the full Engine COMP component-load cost on every preset activation.

`Loadrequest` is a fresh-load command: the host clears any existing
`loaded_preset` and reads the preset tox from disk again. Reinitializing the
already-loaded copy is `Resetrequest`. This distinction matters while authoring:
`Save Engine Tox` on an active engine-room preset invalidates the slot's tox
file stamp, clears the loaded copy, and requests a fresh load so changes to
DAT scripts such as `PRESET_INIT` are visible immediately even when the tox path
is unchanged.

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
`ENGINE_IN` and `ENGINE_OUT` table pair (written automatically by
`SaveEngineTox`), and every live input stream is received by a local receiver
declared there. The host assigns receiver names from `Routeprefix`; it has no
preset-specific passthrough nodes and no hardcoded channel names. An
`ENGINE_IN` table with no input rows is valid for output-only toxes. Missing
required receivers fail load with an explicit input status; missing optional
receivers are diagnostics only. Old toxes with only `ENGINE_CONTRACT` are read
through a legacy fallback, but new exports do not write that table.

Output lanes are created by the host on demand: for each contract TOP output
lane it builds `lane_<name>_src -> lane_<name>_switch -> <name>` (a root
`outTOP` named exactly like the lane). TouchEngine grows the matching Engine
COMP connector at runtime, so no host reload is needed. Lanes live for the
host process lifetime (removing a root out would collapse the connectors the
main process is wired to); `ClearPreset` and undeclared leftover lanes switch
to BLACK, never stale content. The host status DAT reports per-lane state in
the `lanes` row (`<lane>:routed/missing/black`).

Exported tox files save declared input receivers parked (`active = False`).
The host or `EngineIoClass` turns receivers back on only after assigning the
current runtime name, which avoids stale default shared-memory names.

Do not store slot ownership or route state only on the Engine COMP — loading
may clear operator storage. The EngineRoom manager owns slot state; slot
storage is a mirrored/debug copy.

Custom parameters are one-way into TouchEngine. Engine-internal status must
come back through DAT/CHOP outputs or Engine COMP Info CHOPs, never by writing
to a top-level custom parameter.

## Input Readiness Barrier

The host guarantees that a loaded preset does not cook (and does not evaluate
parameter expressions) before its declared `ENGINE_IN` lanes actually carry
data. Without this, expressions reading receiver channels
(`op('rx_chop')['k1']`-style) fail during the load window when shared-memory
receivers exist but have no channels yet — the failure that motivated this
contract section.

Mechanism (`EngineHostClass`):

1. `LoadPreset` parks the loaded preset (`allowCooking = False`) in the same
   script block as `loadTox`, so no frame can run in between. A parked root
   blocks all cooking and parameter evaluation, including external pulls
   (verified empirically; `loadTox` itself does not evaluate child parameter
   expressions synchronously, so the saved tox does not need to be parked).
2. Receivers are configured while parked (setting parameters on a parked COMP
   is safe and does not cook it).
3. For every `chop`/`top` input lane the host creates a host-level probe
   reader (`probe_<lane>`) on the same runtime channel name. Probes are
   generic transport watchers: readiness is `numChans > 0` for CHOP lanes and
   `width > 2` for TOP lanes — the host never knows preset channel names.
   `dat` lanes use the existing host `inDAT` existence check and never block
   on emptiness.
4. A `run`-scheduled poll (`PollInputBarrier`, every 3 frames, slowing to 30
   after ~10 s) waits until every `required` lane is ready. Optional lanes get
   a grace window (60 frames); past it the host activates without them and
   reports `optional_input_skipped:<lanes>` in `input_warning`.
5. Activation destroys the probes and unparks the preset in one script block
   (a probe and a receiver therefore never read the same shared-memory block
   at the same time), then connects outputs and status, runs
   `PRESET_INIT.onActivate`, and reports `ready`.

Host status sequence: `loading -> inputs_configuring -> input_waiting:<lanes>
-> activating -> ready`. While `input_waiting`, output lanes stay BLACK and
`onActivate` has not run. The status DAT exposes `barrier_lanes` (per-lane
ready/waiting) and `barrier_elapsed` (frames spent waiting; `0` means the
barrier passed instantly). A barrier is invalidated by `ClearPreset` /
`Loadrequest` through a generation counter, so stale polls from a previous
load are inert. `Resetrequest` on a preset still behind the barrier is a
no-op: the pending activation runs `onActivate` itself.

Operational notes:

- A required lane whose transmitter never produces data keeps the preset in
  `input_waiting` indefinitely (fail-safe BLACK, surfaced in `Enginestate`).
- Shared-memory segments can outlive a stopped transmitter and feed stale
  data; the barrier detects *presence* of transport, not freshness. Presets
  whose expressions hard-require a channel should mark that lane
  `required = 1` — an optional lane that is genuinely absent still activates
  after the grace window, and the preset's own expressions then see no
  channel.
- Output-only presets (no input rows) pass the barrier instantly.

After activation, the host keeps a lightweight input watchdog alive for
declared CHOP/TOP lanes. It checks the actual loaded receivers' `warnings()`;
if a sender disappears, stale data may remain visible in the receiver, but the
receiver warning is reported as `input_lost:<lanes>` through `input_warning`
and the outer preset's `Engineiowarnings`. The watchdog is diagnostic only:
it does not reload the tox, stop the preset, or switch outputs to BLACK.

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

Optional preset UI lives in an outer-preset child named `PRESET_UI`:

```text
/project1/Content/<Preset>/PRESET_UI
```

The canonical shape (what `Create Preset UI` builds) is a `containerCOMP` with
tag `preset_ui`, without tag `content`, panel size `960x300`, and the same
network placement/visual node size as `NebulaForEngine/PRESET_UI`. The side bar
itself is more permissive: it embeds any panel-capable `PRESET_UI` COMP and
falls back to the inner same-name content panel when `PRESET_UI` is absent or
not panel-capable. `PRESET_UI` is not inside the exported same-name source and
is never saved by `SaveEngineTox`. Keep `h > 0` if the row should show more than
its header.

Host widgets should drive outer preset custom parameters. Use
`parameterCHOP`, DAT, or TOP wiring to feed those values into declared
`ENGINE_IN` lanes (`tx_chop`, `tx_dat`, `tx_top`, etc.) when the engine source
needs them. Remember that `Copycustomparup()` can recreate outer custom
parameters; for auto-synced controls, keep the source of truth in the inner
content or `contentPreset_iPar`.

Native and engine modes receive the same meaning: native mode may drive the
inner source directly; engine mode sends the same commands through the
declared timeline/control receivers; the UI reads status from the status
output.

Live controls from the shared params stream enter through an `ENGINE_IN` row
such as `control tx_control rx_control chop 1`. File/string arguments use DAT
inputs; image or mask streams use TOP inputs.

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

Feedback loops are preset internals, not EngineRoom core API. If a preset must
clear feedback buffers during activation, put that work in its local
`PRESET_INIT.onActivate(context)` hook, for example by calling a local
`resetFeedbacks` DAT that finds/pulses internal `feedbackTOP` reset parameters.

Do not add host/room commands named after preset internals such as
`Resetfeedbacks`. EngineRoom only sends neutral lifecycle commands
(`Loadrequest`, `Clearrequest`, `Resetrequest`). The loaded preset decides what
those lifecycle events mean locally.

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

`EngineIoClass.EnsureOps()` owns creation of managed `tx_*` and `rx_*` nodes,
not their ongoing editor layout. Builder/runtime code may place a managed IO
node when it is first created, but must not keep snapping existing IO nodes
back to canonical coordinates. Native-mode EngineRoom cleanup is likewise
state/transition driven, not a per-frame `UpdatePreset()` refresh.

## Validation Checklist

For each engine-ready preset:

- inner source runs natively through the normal preset output route
- exported tox root exposes its declared inputs, custom parameters, and output
- every `ENGINE_IN.receiver` and every `ENGINE_OUT.source_node` exists inside
  the inner source before `SaveEngineTox`
- the boundary scan passes: no reference escapes above the source
- feedback reset works from local `PRESET_INIT.onActivate` when feedback exists
- side-panel timeline uses the outer command/status layer
- timeline-driven presets expose `timeline tx_timeline rx_timeline chop 0` in
  `ENGINE_IN` and `status out_Status chop 0` in `ENGINE_OUT`, emitting the
  standard status channels
- engine-room output returns to the outer preset selector named
  `<OUT_NAME>_SELECT` before the existing fade/output chain
- no slot available means an explicit unavailable state, not hidden native wake
