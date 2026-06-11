# CuryCue Engine Preset Adaptation Manual

Status: living document. Append reusable lessons after each real migrated
preset.

This manual is the practical companion to
`docs/engine-room-preset-contract.md`. The contract says what an engine-ready
preset must expose; this file records how to adapt real presets without losing
lessons between migrations.

## Fast Checklist

Use this short path before reading the longer runbook.

1. Confirm exactly one intended TouchDesigner instance is open. If there are
   multiple instances, name the target `.toe` and instance before touching
   live state.
2. Confirm a current `.toe` checkpoint before any large migration or
   `SaveEngineTox`.
3. Run `EngineRoomBuilder.SetupPreset()`; do not create the EngineRoom service
   parameters by hand.
4. Read `PresetsRoutingTable`, then check the `ENGINE_IO` output rows: lane
   names must match routing-table outputs; `local_op` must point at the real
   local output op inside the source (setup resolves it structurally from the
   source's TOP output connector).
5. Check native mode first. Ask the operator for the visual check; do not
   replace this with screenshots unless explicitly requested.
6. Classify playback before export. Timeline-driven presets need both
   `timeline chop in 0 rx_timeline src_Timeline` and
   `status chop out 0 out_Status`.
7. Before `SaveEngineTox`, verify every required `ENGINE_IO.local_op` exists
   inside the same-name inner source. If a status row exists, `out_Status`
   must exist, be connected, and emit the standard status channels.
8. Trace parameter errors before editing. A local CHOP read is valid when its
   chain starts from a declared receiver or local generator.
9. Save the tox only after the inner source is self-contained (the boundary
   scan passes) and native still works.
10. After save, verify `Enginesavestatus`, tox file time/size, scoped root
    errors, and then ask the operator to test engine mode through the normal
    UI.

Stop conditions:

- no current `.toe` checkpoint
- multiple TD instances and target is not explicit
- native mode is not visually confirmed
- required `ENGINE_IO` local ops are missing
- migrated `ENGINE_PARAMS` values are zero only because their source was not
  traced
- full validation/export is about to touch a very heavy preset without an
  explicit safe plan

## Core Rule

The inner content container must not look outside the preset by itself.

Outside data enters only through:

- custom parameters on the inner container or tox root
- named input OPs on the inner container or tox root

Use parameters for scalar/config data: resolution, file paths, speed, modes,
seeds, colors, numeric controls.

Use input OPs for live streams: TOP streams, masks, audio CHOPs, shared CHOP
data.

The inner content container is closed over project state. Render logic may
read local children, true custom parameters on the inner root, and declared
receiver nodes. The single boundary criterion is structural: a reference may
point anywhere inside the source subtree and must never escape above it. The
`SaveEngineTox` validator enforces exactly this (see the contract's
"Validation Rule"); node names are never the issue — the reference direction
is.

Do not convert a live stream into custom parameters. If a value comes from the
standard params CHOP, it stays in the local CHOP chain that starts at the
declared params receiver.

When scalar parameters are moved down from the outer preset, create a local
baseCOMP named `ENGINE_PARAMS` inside the inner source and put those custom
parameters there. Render operators read that local base, not the outer preset
and not root-level mirror parameters.

`ENGINE_PARAMS` is for migrated scalar/config values only. It is not a
transport for live MIDI/params/audio streams.

Some authoring settings may remain on the outer preset for convenience, but
the exported tox must own a frozen copy on the inner same-name source. Declare
those copies in `ENGINE_SETTINGS`, then sync them before export. The inner
value must be a plain constant, not an expression pointing back to the outer
preset.

## Native Shape

Keep the editable source at:

```text
/project1/Content/<Preset>/<Preset>
```

Do not replace it with a thin wrapper. The visible patch should stay close to
a normal native preset.

Engine/native switching happens at the selector for the real outer output name
from `/project1/Content/PresetsRoutingTable`. For a routing-table output such
as `PROJ1_OUT`, the outer preset owns:

```text
PROJ1_OUT_SELECT -> <fade/output chain> -> PROJ1_OUT
```

The engine-room code only changes `<OUT_NAME>_SELECT`. Everything after it
stays part of the normal preset route.

## Runbook

Follow this order when adapting one preset. Do not skip ahead to engine
testing before native has been checked.

1. Run the standard setup command:

   ```python
   op('/project1/Content/EngineRoomBuilder').module.SetupPreset(op('/project1/Content/<Preset>'))
   ```

2. Confirm the outer preset got the canonical `EngineRoom` parameters:
   `Enginecapable`, `Rendermode`, `Enginetoxpath`, `Enginesubcomp`,
   `Saveenginetox`, `Enginestate`, `Engineslot`, `Enginesavestatus`,
   `Engineiowarnings` (plus the read-only `EngineWindow` mirrors). There is no
   `Mainoutput` and no `Playbackprofile` parameter; setup removes leftovers.
3. Check `ENGINE_IO`. A fresh table gets one TOP output row whose lane name is
   the first routing-table output and whose `local_op` is resolved from the
   source's TOP output connector. Declare additional lanes only when the
   preset actually consumes/produces those streams.
4. Read `/project1/Content/PresetsRoutingTable` and find the relevant outer
   output names.
5. For each relevant TOP output, confirm the outer selector exists as
   `<OUT_NAME>_SELECT`.
6. Find the inner local TOP that should feed each selector in native mode.
7. List every external dependency inside the inner source.
8. Move live streams to declared receivers (e.g. the standard params CHOP goes
   to `rx_control`).
9. Move scalar/config dependencies to inner `ENGINE_PARAMS`.
10. Initialize required scalar/config values from the canonical source, then
    validate the live value. For projector resolution, use
    `/project1/Content.par.Resolutionw/h`; do not accept `0/0` as a migrated
    `ENGINE_PARAMS` value.
11. Set the inner source parent shortcut to `enginepreset` when render logic
    reads `ENGINE_PARAMS`.
12. Replace render references to project state with local reads:
    `parent.enginepreset.op('ENGINE_PARAMS').par.<Name>`, declared receiver
    nodes, or local children.
13. Classify playback as realtime-generative or timeline-driven before export.
    This is mandatory. Check the same-name inner source for
    `AnimationTimeControl`, `TIMELINE`, `animationCOMP`, movie players, or any
    local playhead/frame logic. If any of these are present, stop treating the
    preset as a simple realtime preset until the timeline contract is either
    implemented or explicitly ruled out. If the preset is timeline-driven, add
    this `ENGINE_IO` row:

    ```text
    timeline  chop  in  0  rx_timeline  src_Timeline
    ```

14. Add or confirm feedback reset if feedback TOPs exist.
15. Check native mode before saving tox. Use the normal preset UI path and ask
    the user for a visual check.
16. Export the inner source with `SaveEngineTox`.
17. Test engine-room mode only through the normal user activation path. Do not
    test by directly assigning `Armed=True`; use the UI/cue path or the same
    pulse that the UI uses.
18. After the user confirms the image, verify facts: scoped preset errors,
    `Enginestate`, `Engineslot`, and the routed slot/output state.

Before export, remove every render dependency from the inner source to the
outer preset. The native route must still work after this cleanup, before any
engine test starts.

When validating errors, trace before changing anything. For every parameter
error, confirm that the referenced OP exists, the referenced channel exists,
and the source COMP is actually cookable in the mode being tested. A local
CHOP read such as `op('Speed')[0]` is acceptable if `Speed` is a local child
and its input chain starts from a declared input or local generator.

When a preset has both a root params CHOP and a module-level params CHOP, both
must select the same root receiver by a valid local path. A module-level CHOP
inside `<Preset>/<Preset>/<Module>` usually needs `../rx_control`, not
`rx_control`. Validate by temporarily enabling the native route and confirming
each CHOP has the expected channel count.

Do not save a tox while required `ENGINE_PARAMS` values are zero because their
old source could not be found. Resolve the source first.

Do not save a tox while required `ENGINE_SETTINGS` rows are unsynced. The
saved inner source must contain the actual value as a constant. For player
presets, the first required row is usually:

```text
file  File  File  file  1
```

After restoring an older tox or inner-source version, validate the contract
again before saving. Restores can leave `ENGINE_IO` rows from a newer contract
while the matching inner nodes are missing (commonly a `status` row with no
inner `out_Status`). Fix the inner source, or remove the row only if the
preset is genuinely not timeline/status driven.

Do not keep default required `ENGINE_IO` input rows if the preset does not
actually consume those live streams. A movie player that only needs a frozen
file path and a local TOP output may declare only its real output row during a
staged first pass.

Do not treat `td_get_errors` on a parked source COMP as final evidence. If the
source is parked because engine mode is active, make it cookable for
validation, then park it again if the outer preset is not armed or active.

Do not hardcode Shared Memory or Spout names while adapting a preset. The
authoring contract names roles in `ENGINE_IO`; `EngineIoClass` assigns
matching runtime names to the outer transmitter and inner receiver. If TD
reports a stale "name already exists" error, use the shared pair-reset path
rather than renaming one OP by hand.

Do not leave generated `tx_*` transmitters active on inactive presets. They
are service IO, not always-on render nodes. Remember that `tx_*` input wires
are user-owned after creation: `source_op` only seeds the first connection,
and route changes must not rewire a user-authored stream.

Do not save shared-memory receivers active in the exported tox.
`SaveEngineTox` parks declared input receivers before saving and restores the
live authoring source afterward.

Do not drive activation tests by assigning `Armed=True` directly. `Armed` can
be bound or controlled by the cue/UI layer, and direct writes may not
reproduce the real route.

## Reusable Rules So Far

Do not duplicate show routing in every preset. `PresetsRoutingTable` owns
where outer outputs go. Each preset only declares which local output feeds a
given outer output lane, and lane names match the routing table.

`EngineRoomBuilder.SetupPreset()` is the first step of every migration. It
owns the canonical service parameters, `EngineIoClass`, the IO sources,
`ENGINE_IO`, and the output selector. Do not create those by hand.

If `ENGINE_IO` already exists but is empty or has wrong headers, setup repairs
it to a single structurally-resolved TOP output row. An empty `ENGINE_IO` is
not a valid starting point for `SaveEngineTox`.

`local_op` names are the preset author's business. If a preset's local output
has another name, declare it in `ENGINE_IO` instead of renaming nodes to
satisfy tooling — the validator never checks names, only reference direction
and table integrity.

Existing native output routes should be preserved where possible. Engine
output returns to the outer preset before the normal fade/output path, so the
mixer keeps seeing the same preset boundary.

Scalar data from the show environment becomes custom parameters, not extra
wires, unless it is genuinely a live stream.

Values derived inside the inner source stay local. If a shader parameter can
read a local CHOP, do not route that value through outer or root custom
parameters.

When a render value ultimately comes from the standard live params stream,
trace the whole local CHOP chain before changing expressions. It is valid for
a consumer inside the source to read a local derived CHOP, as long as that
chain starts at the declared params receiver.

Inside nested COMPs, do not rely on ambiguous short reads such as `op('null4')`
from a sibling operator. If the referenced node is a sibling of the consumer,
use an explicit local scope such as `parent().op('null4')`.

Treat `parent(2)` as suspicious, not automatically wrong. Trace the target. If
it still resolves inside the exported source, prefer a clearer relative local
path. If it escapes the source, move the value through `ENGINE_PARAMS` or a
declared receiver. The validator computes this structurally: `parent(N)` is an
error only when it actually steps above the source root for that operator's
depth.

Do not manually rewrite internals of TouchDesigner system clones (camera/
viewport helpers, the standard local time network). Their inherited
expressions may contain `parent(N)` and system paths and reset from the clone
master. The export validator skips descendants of system clones and accepts
`/sys`, `/ui`, `/local` references; authoring checks should focus on
user-owned preset nodes.

Panel values used as render data are not available as UI panels inside
TouchEngine. If the value matters for the render, turn it into a scalar
setting inside `ENGINE_PARAMS` or a declared live stream.

Any absolute media or asset path inside the source is part of the engine
contract. It must become a parameter or a project-relative path before the tox
is portable.

Engine loaded state is not proof that the preset can render. Validate the
levels separately:

- Engine process: `engine_running == 1`
- host component: `component_loaded == 1`
- host command accepted: numeric `Loadrequest` changed and host status `ready`
- preset output: the outer `<OUT_NAME>_SELECT` receives the slot output and
  the picture is non-black or matches the expected visual signature

Do not launch an Engine COMP by changing `file` and pulsing every lifecycle
button in one script. Bring up the process first, then initialize the
component. The bad pattern can create a heavy TouchEngine process stuck in
launch with no clear operator error.

Add diagnostics before trusting a migrated tox: an internal `errorDAT` plus a
small DAT/CHOP status output. This is the only practical way to see failures
that happen inside TouchEngine when the main patch only shows `Loading`.

Feedback reset is conditional. If feedback TOPs exist, the source needs an
explicit reset hook; if not, do not add ceremony. At reset time, find feedback
TOPs inside the current source dynamically — never from saved absolute paths.

Playback must be classified before adaptation work starts. A
realtime-generative preset and a timeline-driven preset are different
contracts. Inspect the inner source for time/playhead logic before declaring a
preset realtime-only.

If a preset needs to expose a rare panel window from inside TouchEngine, add a
`windowCOMP` named `ENGINE_WINDOW` to the same-name inner source, point its
`winop` at the local panel/TOP, use `justifyoffsetto = primarydisplay` and
`vsyncmode = disabled`, then rerun `SetupPreset()` so the outer mirrors and
the `WIN` indicator update.

## Playback Classes

Realtime-generative presets may keep their own local time inside the engine.
They should support simple play/reset/status where useful, but do not promise
exact frame seeking.

Timeline-driven presets must accept an explicit frame/play/start/end/rate
contract and should seek repeatably. When they declare a status row, the
normal local shape is:

```text
status_Timeline -> out_Status
```

emitting:

```text
ready frame seconds duration start end rate play speed loop error
```

Do not force every preset into the timeline-driven class. That creates extra
outer machinery and keeps too much state alive in the main process.

## Timeline Player Runbook

Use this order for movie-player presets:

1. Run `SetupTimelinePlayerPreset()` for one player, or
   `SetupTimelinePlayerPresets(content, prefix=...)` for a batch. These are
   authoring helpers only; they must not be called every frame, and rerunning
   them on a hand-arranged preset will rewrite the player `ENGINE_IO` rows —
   do not rerun without a reason.
2. Add `ENGINE_SETTINGS` rows for frozen scalar/config settings. For players:
   `file File File file 1`. Do not freeze playback speed through
   `ENGINE_SETTINGS` when it is controlled live by the shared params stream.
3. Create matching custom parameters on the inner same-name source and copy
   current outer values into them as constants.
4. Make render logic read the inner constants, not the outer preset.
5. Confirm `timeline chop in 0 rx_timeline src_Timeline` in `ENGINE_IO` and
   that `rx_timeline` feeds the local timeline command path. Timeline
   channels: `frame`, `seconds`, `duration`, `start`, `end`, `rate`, `play`,
   `speed`, `loop`, `seek_request`, `seek_frame`, `reset_request`, `armed`,
   `activefade`.
6. Add `control chop in 1 rx_control src_Params` when the player needs live
   shared params such as `PlayerSpeed`. Make the inner `Speed` parameter read
   from `rx_control['PlayerSpeed']` when that channel is the speed authority;
   keep the parameter (local expressions may read `parent().par.Speed`) but
   make it read-only.
7. Confirm `status chop out 0 out_Status` and that the local status script
   CHOP feeds an `outCHOP` named `out_Status` emitting the standard channels.
   Do not expose status through editable outer custom parameters.
8. Ask the user to confirm native video output visually.
9. Save the engine tox and confirm the exported tox contains the frozen file
   path, `rx_timeline`, optional `rx_control`, `out_Status`, and the declared
   output op.
10. Set `Rendermode=engine_room` only after the player has passed native
    validation and tox save, then ask the user to activate engine mode
    normally and confirm video/timeline behavior visually.

The outer `src_Timeline` and inner `rx_timeline` are a shared-memory pair.
`EngineIoClass` owns the runtime names. If a loaded tox logs a warning about a
default shared-memory name before the host finishes assigning routes, check
the host status and receiver route before renaming anything by hand.

## Learning Rule

Do not turn one migrated preset into a special-case contract.

Write every lesson in this order:

1. general rule
2. why it exists
3. how to validate it
4. optional example, clearly marked as non-normative

After each migration, record only reusable lessons here: a new required
contract rule, a new validation check, a repeatable adaptation pattern, or a
known anti-pattern. Preset-specific evidence belongs in the changelog entry
for that migration.
