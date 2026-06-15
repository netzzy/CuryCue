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
4. Read `PresetsRoutingTable`, then check the `ENGINE_OUT` output rows:
   `route` names must match routing-table outputs; `source_node` must point at
   the real local output op inside the source (setup resolves it structurally
   from the source's TOP output connector).
5. Check native mode first. Ask the operator for the visual check; do not
   replace this with screenshots unless explicitly requested.
6. Classify playback before export. Timeline-driven presets need both
   `timeline tx_timeline rx_timeline chop 0` in `ENGINE_IN` and
   `status out_Status chop 0` in `ENGINE_OUT`.
7. Before `SaveEngineTox`, verify every required `ENGINE_IN.receiver` and
   `ENGINE_OUT.source_node` exists inside the same-name inner source. If a
   status row exists, `out_Status` must exist, be connected, and emit the
   standard status channels.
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
- required `ENGINE_IN.receiver` or `ENGINE_OUT.source_node` ops are missing
- full validation/export is about to touch a very heavy preset without an
  explicit safe plan

## Core Rule

The inner content container must not look outside the preset by itself.

Outside data enters only through declared `ENGINE_IN` lanes:

- DAT receivers for file paths, strings, tables, and structured config
- CHOP receivers for numeric controls, toggles, speed, timeline, audio, and
  other channel data
- TOP receivers for imagery, masks, and texture streams

The inner content container is closed over project state. Render logic may
read local children and declared receiver nodes. The single boundary criterion
is structural: a reference may
point anywhere inside the source subtree and must never escape above it. The
`SaveEngineTox` validator enforces exactly this (see the contract's
"Validation Rule"); node names are never the issue — the reference direction
is.

Do not convert a live stream into custom parameters. If a value comes from the
standard params CHOP, it stays in the local CHOP chain that starts at the
declared params receiver.

Do not freeze outer parameters into the tox through helper tables. Model every
boundary value as a DAT, CHOP, or TOP lane.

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
3. Check `ENGINE_IN`/`ENGINE_OUT`. A fresh setup gets an empty `ENGINE_IN` and
   one TOP output row in `ENGINE_OUT`, whose `route` is the first routing-table
   output and whose `source_node` is resolved from the source's TOP output
   connector. Declare additional lanes only when the preset actually
   consumes/produces those streams.
4. Read `/project1/Content/PresetsRoutingTable` and find the relevant outer
   output names.
5. For each relevant TOP output, confirm the outer selector exists as
   `<OUT_NAME>_SELECT`.
6. Find the inner local TOP that should feed each selector in native mode.
7. List every external dependency inside the inner source.
8. Move every external dependency to a declared receiver: DAT for file/string
   arguments, CHOP for numeric/control/timeline data, TOP for texture streams.
9. Replace render references to project state with local reads from declared
   receiver nodes or local children.
10. Classify playback as realtime-generative or timeline-driven before export.
    This is mandatory. Check the same-name inner source for
    `AnimationTimeControl`, `TIMELINE`, `animationCOMP`, movie players, or any
    local playhead/frame logic. If any of these are present, stop treating the
    preset as a simple realtime preset until the timeline contract is either
    implemented or explicitly ruled out. If the preset is timeline-driven, add
    this `ENGINE_IN` row:

    ```text
    timeline  tx_timeline  rx_timeline  chop  0
    ```

11. Add or confirm feedback reset if feedback TOPs exist.
12. Check native mode before saving tox. Use the normal preset UI path and ask
    the user for a visual check.
13. Export the inner source with `SaveEngineTox`.
14. Test engine-room mode only through the normal user activation path. Do not
    test by directly assigning `Armed=True`; use the UI/cue path or the same
    pulse that the UI uses.
15. After the user confirms the image, verify facts: scoped preset errors,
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

Do not save a tox while a required boundary value still lives only on the
outer preset. Add the correct DAT/CHOP/TOP receiver first and validate the
live value through that receiver.

After restoring an older tox or inner-source version, validate the contract
again before saving. Restores can leave `ENGINE_IN`/`ENGINE_OUT` rows from a
newer contract while the matching inner nodes are missing (commonly a `status`
row with no inner `out_Status`). Fix the inner source, or remove the row only
if the preset is genuinely not timeline/status driven.

Do not keep default required `ENGINE_IN` rows if the preset does not
actually consume those live streams. A file-backed preset should declare a DAT
input for the file path only when the file path is still an external boundary
value; otherwise it may declare only its real output row during a staged first
pass.

Do not treat `td_get_errors` on a parked source COMP as final evidence. If the
source is parked because engine mode is active, make it cookable for
validation, then park it again if the outer preset is not armed or active.

Do not hardcode Shared Memory or Spout names while adapting a preset. The
authoring contract names roles in `ENGINE_IN`; `EngineIoClass` assigns
matching runtime names to the outer transmitter and inner receiver. If TD
reports a stale "name already exists" error, use the shared pair-reset path
rather than renaming one OP by hand.

Do not leave generated `tx_*` transmitters active on inactive presets. They
are service IO, not always-on render nodes. Remember that `tx_*` input wires
are user-owned after creation; route changes must not rewire a user-authored
stream.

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
`ENGINE_IN`, `ENGINE_OUT`, and the output selector. Do not create those by hand.

If an old `ENGINE_IO` exists, setup migrates it to `ENGINE_IN`/`ENGINE_OUT` and
removes the legacy table. An empty `ENGINE_OUT` is not a valid starting point
for `SaveEngineTox`.

Local output node names are the preset author's business. If a preset's local
output has another name, declare it as `ENGINE_OUT.source_node` instead of
renaming nodes to satisfy tooling — the validator never checks names, only
reference direction and table integrity.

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
path. If it escapes the source, move the value through a declared DAT, CHOP,
or TOP receiver. The validator computes this structurally: `parent(N)` is an
error only when it actually steps above the source root for that operator's
depth.

Do not manually rewrite internals of TouchDesigner system clones (camera/
viewport helpers, the standard local time network). Their inherited
expressions may contain `parent(N)` and system paths and reset from the clone
master. The export validator skips descendants of system clones and accepts
`/sys`, `/ui`, `/local` references; authoring checks should focus on
user-owned preset nodes.

Panel values used as render data are not available as UI panels inside
TouchEngine. If the value matters for the render, turn it into a declared DAT,
CHOP, or TOP input.

Any absolute media or asset path inside the source is part of the engine
contract. It must become a DAT input value or a project-relative local path
before the tox is portable.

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

## Timeline-Driven Preset Runbook

Use this order for presets that need explicit timeline control:

1. Run `SetupPreset()` once, either from the EngineRoom `Setup` page or through
   the canonical builder call. This creates only the service page, base output
   lane, gate, `ENGINE_IN`, and `ENGINE_OUT`; it does not infer content type.
2. Use the preset's `EngineRoom` page capability buttons:
   `Addtimelineio` for `timeline/status`, `Addchopinput` for a live CHOP
   stream, `Addtopinput` for a TOP stream, `Adddatinput` for a DAT argument
   stream, and `Addoutputlane` for extra routing-table TOP outputs. These
   actions upsert rows and preserve existing `ENGINE_IN`/`ENGINE_OUT`.
3. Add DAT/CHOP/TOP input rows for any remaining external values. File paths
   and string arguments use DAT inputs; speed/control values use CHOP inputs;
   image or mask streams use TOP inputs.
4. Make render logic read local receiver nodes, not the outer preset.
5. Confirm `timeline tx_timeline rx_timeline chop 0` in `ENGINE_IN` and that
   `rx_timeline` feeds the local timeline command path. Timeline
   channels: `frame`, `seconds`, `duration`, `start`, `end`, `rate`, `play`,
   `speed`, `loop`, `seek_request`, `seek_frame`, `reset_request`, `armed`,
   `activefade`.
6. Add an `ENGINE_IN` row such as `control tx_control rx_control chop 1` when
   the preset needs live shared params. Make any local derived parameter read
   from `rx_control` when that channel is the authority; keep local expressions reading local
   parameters or local CHOPs, not the outer preset.
7. Confirm `status out_Status chop 0` in `ENGINE_OUT` and that the local status
   script CHOP feeds an `outCHOP` named `out_Status` emitting the standard channels.
   Do not expose status through editable outer custom parameters.
8. Ask the user to confirm native output visually.
9. Save the engine tox and confirm the exported tox contains the declared
   receivers, status output, and declared TOP outputs.
10. Set `Rendermode=engine_room` only after the preset has passed native
    validation and tox save, then ask the user to activate engine mode normally
    and confirm behavior visually.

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
