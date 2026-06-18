# Changelog

## [2026-06-18] EngineRoom setup creates preset init stub

- `Setup selected preset` now creates a missing inner-source `PRESET_INIT`
  textDAT with no-op `onActivate(context)` / `onRelease(context)` hooks, while
  leaving existing preset init code untouched.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `docs/engine-room-preset-contract.md`,
  `ADR/0022-shared-engine-room-for-content-presets.md`, live
  `/project1/Content/EngineRoomBuilder`.
- Migrations: no DB migration. Existing presets with `PRESET_INIT` are not
  rewritten.

## [2026-06-12] EngineRoom managed IO keeps author layout

- EngineRoom managed `tx_*` / `rx_*` nodes now receive canonical network
  coordinates only when they are first created. Later `EnsureOps()` /
  `UpdatePreset()` calls no longer move user-positioned IO nodes.
- Native-mode EngineRoom cleanup is now transition-gated instead of running
  `UpdatePreset()` every content frame for every engine-capable preset.
- Affected files: `SRC/CuryCue/EngineIoClass.py`,
  `SRC/ContentClasses/BasePresetContentClass.py`,
  `ADR/0022-shared-engine-room-for-content-presets.md`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] EngineRoom output lane source inference

- Fixed EngineRoom builder output setup for multi-output presets. `SetupPreset()`
  now adds missing TOP `ENGINE_OUT` rows for every routed outer output the
  preset actually exposes, while preserving existing rows.
- `Add Output Lane` now recalculates the selected route's `source_node` from
  the inner source route name first (`LED_OUT -> LED_OUT`) and only uses the
  main/source TOP fallback for the default projector route
  (`PROJ1_OUT -> PROJ_OUT`).
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: rerun `SetupPreset()` to add missing output rows; use
  `Add Output Lane` on a selected route to repair an existing wrong row.

## [2026-06-12] Silence cue selection debug print

- Removed a stray `print(self.cueSwitchBlock)` from cue selection UI callbacks
  that spammed `False` in the Textport on cue changes.
- Affected files: `SRC/CuryCue/CuryCueUIClass.py`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] PRESET_UI host panel convention

- Added the optional outer-preset `PRESET_UI` container convention for
  host-side preset widgets. ContentSystemBarV2 now embeds `PRESET_UI` when it
  exists and falls back to the inner same-name content panel for older presets.
  Timeline and waveform discovery still use the inner content source.
- EngineRoomBuilder now adds a read-only-safe `Create Preset UI` pulse on the
  EngineRoom page. It creates an idempotent bare `containerCOMP` with tag
  `preset_ui`, no `content` tag, Nebula-style `960x300` panel size, canonical
  network placement, and current `Armed` cook state. The EngineRoom setup
  target menu now includes already engine-capable presets so authors can rerun
  the idempotent builder to refresh scaffold controls.
- `BasePresetContentClass` gates `PRESET_UI.allowCooking` from outer `Armed` in
  native and engine modes while keeping the engine-mode inner source parked.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/ContentClasses/BasePresetContentClass.py`,
  `SRC/CuryCue/ContentSystemBarV2.py`,
  `ADR/0021-content-system-bar-performance-boundary.md`,
  `ADR/0023-preset-ui-panel-convention.md`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: rerun `EngineRoomBuilder.SetupPreset()` on engine-capable
  presets to add the `Create Preset UI` pulse; create `PRESET_UI` only for
  presets that need host-side widgets. No SQLite migration.

## [2026-06-12] EngineRoom reports post-ready input loss

- Added a post-activation input watchdog in `EngineHostClass`. After a preset
  reaches `ready`, the host periodically checks declared CHOP/TOP receivers for
  transport warnings and reports `input_lost:<lanes>` through the existing
  `input_warning` / `Engineiowarnings` path. Output routing is not changed:
  stale frames remain preferable to surprise blackout during a show.
- `EngineRoomClass` now keeps reading host `input_warning` even for already
  ready presets, so warnings clear or appear without reloading the preset.
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `TOX/engine_hosts/EngineHost.v0.tox`,
  `docs/engine-room-preset-contract.md`,
  `ADR/0022-shared-engine-room-for-content-presets.md`, `docs/changelog.md`.
- Migrations: re-save `TOX/engine_hosts/EngineHost.v0.tox` and restart engine
  slots; no preset tox or SQLite migration.

## [2026-06-12] EngineRoom input readiness barrier

- Engine presets no longer cook or evaluate parameter expressions before
  their declared `ENGINE_IN` lanes carry data. `EngineHostClass.LoadPreset()`
  parks the loaded preset (`allowCooking = False`) in the same script block
  as `loadTox`, configures receivers while parked, creates generic host-level
  probe readers per chop/top lane, and a polled barrier
  (`PollInputBarrier`) unparks the preset, connects outputs, and runs
  `PRESET_INIT.onActivate` only when required lanes are ready. Fixes
  load-time failures of receiver-reading expressions in TouchEngine
  (NebulaForEngine `op(...)['k1']`-style) that worked in native.
- Optional lanes (the common case: all current presets declare
  `required = 0`) wait inside a 60-frame grace window, then activation
  proceeds and `input_warning` reports `optional_input_skipped:<lanes>`.
  Required lanes hold the preset in `input_waiting:<lanes>` (output BLACK,
  no init) until data arrives. New host status sequence:
  `loading -> inputs_configuring -> input_waiting -> activating -> ready`;
  status DAT gains `barrier_lanes` and `barrier_elapsed` rows. Barrier
  generations make stale polls inert; `Resetrequest` behind the barrier is a
  no-op (the pending activation runs `onActivate` itself).
- `EngineRoomClass` treats `input_waiting` as a re-request trigger on tox
  change and surfaces it in the preset's `Enginestate`.
- Fixed the host `host_Errors` errorDAT callbacks: the DAT carried parameter
  callbacks by mistake and spammed `Cannot find function named: onError`;
  it now holds a valid `onError` stub. Host tox root renamed back to
  `EngineHost`.
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `TOX/engine_hosts/EngineHost.v0.tox`,
  `docs/engine-room-preset-contract.md`,
  `ADR/0022-shared-engine-room-for-content-presets.md`, `docs/changelog.md`.
- Migrations: re-save `TOX/engine_hosts/EngineHost.v0.tox` (done) and restart
  engine slots (`unload` + `initialize`); preset tox files need no re-save.

## [2026-06-12] EngineRoom builder uses canonical authoring layout

- EngineRoom preset setup now places the managed scaffold nodes in the
  Nebula-style layout, including the Engine Room annotation underlay.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineIoClass.py`, `docs/changelog.md`.
- Migrations: rerun `EngineRoomBuilder.SetupPreset()` on existing presets to
  refresh the scaffold layout; no SQLite migration.

## [2026-06-12] EngineRoom removes feedback-specific host reset API

- Removed the preset-specific `Resetfeedbacks`/`ResetFeedbacks` naming from
  EngineRoom core. The host now exposes a neutral loaded-preset reset path:
  `Resetrequest` / `Resetpreset` -> `ResetLoadedPreset()` ->
  `PRESET_INIT.onActivate(context)`.
- Feedback buffer resets are now documented as preset-local behavior inside
  `PRESET_INIT`, not as EngineRoom host commands.
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineHostParExecCallbacks.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `TOX/engine_hosts/EngineHost.v0.tox`,
  `docs/engine-room-preset-contract.md`,
  `ADR/0022-shared-engine-room-for-content-presets.md`, `docs/changelog.md`.
- Migrations: refresh/save `TOX/engine_hosts/EngineHost.v0.tox`; no SQLite
  migration.

## [2026-06-12] Direct-only guard for manual preset release

- Right-click manual release on ContentSystemBarV2 rows now works only for
  presets whose `Active` field was last set by a `DirectOnly` cue.
  `ReleaseContentPreset()` denies other presets with a `ui.status` message, so
  show-critical content raised by regular stored cues cannot be unloaded by an
  accidental right-click.
- `RunCue()` stamps a new `ACTIVE_FIELDS.loaded_by_direct` provenance flag on
  every field the executed cue touches. The flag resets when `UpdateFromDb()`
  rebuilds active fields (database reload), and is never set for manually
  armed presets — both intentionally fail safe (release denied).
- Affected files: `SRC/CuryCue/CuryCueClass.py`,
  `SRC/CuryCue/CuryCueStructsDef.py`,
  `ADR/0021-content-system-bar-performance-boundary.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] EngineRoom reloads active saved toxes

- Fixed EngineRoom active-preset save/reload lifecycle. Saving an engine-room
  tox now invalidates the active slot's loaded copy, clears the host preset, and
  requests a fresh load from disk instead of reusing `loaded_preset` when the
  tox path did not change. The slot also tracks a tox file stamp so later
  updates to the same path are not treated as already loaded.
- `EngineHostClass.LoadPreset()` now treats `Loadrequest` as a fresh load from
  disk; cheap same-copy reinitialization remains `Resetrequest`.
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineRoomBuilder.py`,
  `TOX/engine_hosts/EngineHost.v0.tox`,
  `docs/engine-room-preset-contract.md`,
  `ADR/0022-shared-engine-room-for-content-presets.md`, `docs/changelog.md`.
- Migrations: refresh/save `TOX/engine_hosts/EngineHost.v0.tox`; no SQLite
  migration.

## [2026-06-12] EngineRoom removes frozen settings table

- Removed the `ENGINE_SETTINGS` / frozen outer-to-inner settings path. Engine
  presets now move all boundary values through explicit DAT, CHOP, or TOP
  lanes declared in `ENGINE_IN` / `ENGINE_OUT`.
- `SetupPreset()` and `SaveEngineTox()` clean up legacy `ENGINE_SETTINGS`
  tables instead of creating or syncing them.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `ADR/0022-shared-engine-room-for-content-presets.md`,
  `docs/engine-room-preset-contract.md`,
  `docs/engine-preset-adaptation.md`, `docs/changelog.md`.
- Migrations: delete existing `ENGINE_SETTINGS` tableDATs from engine-capable
  presets; no SQLite migration.

## [2026-06-12] EngineDemoPlayer movie playback index cleanup

- Replaced the hard-coded `moviefilein1.index` calculation with local playback
  Script CHOP helpers. Movie length and source sample rate now come from
  `movieInfo`, speed comes from the local `Speed` CHOP, and the Movie File In
  TOP references a simple `moviePlaybackIndex` channel.
- Affected files: `SRC/CuryCue/MoviePlaybackCallbacks.py`,
  `TOX/engine_presets/EngineDemoPlayer.tox`, `docs/changelog.md`.
- Migrations: none. Existing EngineDemoPlayer live operators were updated and
  the preset tox was re-exported.

## [2026-06-12] Cue list flag edits refresh immediately

- Fixed cue-list edits for icon-backed flags. `D`/direct mode and
  `linked`/chain now normalize edited text against the cue model, so entering
  `0` clears the flag instead of comparing against a rendered icon cell.
- Cue-list render refresh now also pulses the visible cue lister widgets, so
  the edited flag updates immediately without reinitializing CuryCue. The
  refresh is guarded so lister `onSelectRow` callbacks cannot run a cue.
- Affected files: `SRC/CuryCue/InTableEditBase.py`,
  `SRC/CuryCue/CuryCueClass.py`, `SRC/CuryCue/CuryCueUIClass.py`,
  `ADR/0004-ui-mode-and-lister-selection-safety.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] EngineRoom preset page readability cleanup

- EngineRoom preset setup now recreates the parameter page with the readable
  section dividers used on CireWheel. The technical `Enginecapable` flag is
  shown last as read-only `Allow Engine Room`; operators still switch runtime
  mode through `Render Mode`.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: none. Existing presets refresh this layout when
  `EngineRoomBuilder.SetupPreset()` is rerun.

## [2026-06-12] EngineRoom contract split into ENGINE_IN / ENGINE_OUT

- Split the overloaded `ENGINE_IO` authoring/contract table into `ENGINE_IN`
  (`name transmitter receiver kind required`) and `ENGINE_OUT`
  (`route source_node kind required`). Runtime readers keep a read-only legacy
  fallback for old `ENGINE_IO` / `ENGINE_CONTRACT` toxes, but new exports write
  only the split tables.
- Updated the builder, room, preset IO, host loader, ADR 0022, and engine
  adaptation docs to use the split schema and explicit `source_node` outputs.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineIoClass.py`,
  `SRC/CuryCue/EngineHostClass.py`,
  `ADR/0022-shared-engine-room-for-content-presets.md`,
  `docs/engine-room-preset-contract.md`,
  `docs/engine-preset-adaptation.md`, `docs/changelog.md`,
  `CuryCue201_32820.14.toe`.
- Migrations: live `EngineDemoPlayer` and `CireWheel` tables were migrated from
  `ENGINE_IO` to `ENGINE_IN`/`ENGINE_OUT`; both preset tox files were
  re-exported and verified to contain `ENGINE_IN`/`ENGINE_OUT` with no stale
  `ENGINE_CONTRACT`.

## [2026-06-12] Header popup menu cleanup

- Removed the dead legacy auto-switch options from
  `/project1/CuryCueUI/HEAD_ROW/popMenu`. The header popup now exposes only
  `Write Selected Fields to Cue`; the old sync/switch/accumulate modes remain
  disconnected instead of being revived.
- Affected files: `SRC/CuryCue/UIHeadPopupMenuCallback.py`,
  `CuryCue201_32820.toe`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] Direct Cue D-column edit fix

- Fixed the cue-list `D` column so entering `0` clears `DirectOnly` back to
  `Stored`. The edit callback now compares against the cue model's real
  `update_mode` instead of the icon cell's rendered `prevText`.
- Affected files: `SRC/CuryCue/InTableEditBase.py`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] EngineRoom: ENGINE_IO names both endpoints (transmitter / receiver)

- `ENGINE_IO` is now `name kind dir required transmitter receiver`. The previous
  single `local_op` column named only the inner node while the outer transmitter
  was an implicit `tx_<name>` convention — hidden knowledge. Both endpoint node
  names are now stored explicitly, so the table is self-documenting.
- Mapping: input rows are `... transmitter=tx_<name> receiver=rx_<name>`; output
  rows are `... transmitter=<inner render node> receiver=<empty>` (the producing
  end of an output is naturally inside the source).
- Updated every reader (builder, room, IoClass, host) to take the inner node
  from the direction-correct column (`receiver` for inputs, `transmitter` for
  outputs) and the exported `ENGINE_CONTRACT` to carry both columns.
- Migrated the live `ENGINE_IO` tables of both exemplars and re-exported.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineIoClass.py`,
  `SRC/CuryCue/EngineHostClass.py`, `TOX/engine_presets/CireWheel.tox`,
  `TOX/engine_presets/EngineDemoPlayer.tox`, `CuryCue201_32820.toe`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-12] EngineRoom: drop the `source_op` column from ENGINE_IO

- Removed the `source_op` column. `ENGINE_IO` is now
  `name kind dir required local_op` (matching the exported `ENGINE_CONTRACT`,
  which never had it). The column was an ad-hoc seed: it recorded which outer
  op should auto-wire into a transmitter — duplicating what the `tx_<name>`
  input wire already says.
- The table declares only the receiver (`local_op` = `rx_<name>`); the
  transmitter is the `tx_<name>` convention and is created empty by
  `EngineIoClass.EnsureOps()`. The user wires their own stream into `tx_<name>`.
  Native/engine switching only renames the shared-memory channel on both ends.
- The one builder-generated source (timeline) is now wired explicitly:
  `AddTimelineProfile` connects `src_Timeline -> tx_timeline` instead of relying
  on a `source_op` auto-connect at route time.
- Validator no longer references `source_op`; a required input is checked by
  whether anything is wired into its `tx_<name>`.
- Migrated the live `ENGINE_IO` tables of both exemplars (dropped the column)
  and re-exported.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineIoClass.py`,
  `TOX/engine_presets/CireWheel.tox`,
  `TOX/engine_presets/EngineDemoPlayer.tox`, `CuryCue201_32820.toe`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: none (the live tables were migrated in-session; no DB schema).

## [2026-06-12] EngineRoom: type-named preset inputs (CHOP / TOP / DAT), add TOP input

- Renamed the preset input capabilities to the TD data type instead of invented
  semantics: the EngineRoom page now has "Add CHOP input" / "Add TOP input" /
  "Add DAT input" (was "Add Control Input", no TOP at all). A line into a preset
  is just a typed channel; the scaffolding does not care what the data means.
- The buttons now create the transmitter eagerly. Previously "Add Control Input"
  made `src_Params` + `rx_control` but no `tx_control` (the transmitter was only
  built later by EngineIoClass at route time), so the receiver sat orphaned on a
  stale `SharedMemory1`. Now each `AddInput(kind)` upserts an `ENGINE_IO` row and
  calls the existing generic `EngineIoClass.EnsureOps()`, which builds
  `tx_<type>` (sharedmemoutCHOP / syphonspoutoutTOP / nullDAT) + `rx_<type>` for
  all three families at once — no per-type code in the builder.
- TOP input was missing entirely though the runtime already supported
  `kind=top`; it is now exposed.
- Removed the dead per-type helpers (`AddControlInput`, `AddDatInput`,
  `_ensure_control_*`, `_ensure_dat_input_*`) and the accidental unused `control`
  lanes from the CireWheel and EngineDemoPlayer exemplars (re-exported).
- `timeline` / `status` stay named protocol rows (timeline profile), not raw
  typed lines.
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineIoClass.py`, `TOX/engine_presets/CireWheel.tox`,
  `TOX/engine_presets/EngineDemoPlayer.tox`, `CuryCue201_32820.toe`,
  `docs/engine-room-preset-contract.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-11] EngineRoom: unified content init hook (native == engine)

- Removed a native/engine asymmetry in the preset init hook. Previously the
  engine host called `onEngineLoad`/`onEngineReset`/`onEngineReuse` while the
  room called `onNativeLoad` — and native fired the hook only on release, never
  on activation. So an init sequence authored in a preset behaved differently
  (or not at all) between modes.
- A preset's `PRESET_INIT` module (mode-neutral name — it is the preset's init,
  not an engine-only thing) now implements one mode-agnostic pair,
  `onActivate(context)` / `onRelease(context)`, fired identically on
  arm/disarm in both modes: engine inside TouchEngine
  (`EngineHostClass._runContentInit` on load/reset/clear), native in the main
  process (`EngineRoomClass.NativeActivationSync` on arm/disarm transitions).
  `context['mode']` is `'native'`/`'engine'`. Legacy per-mode names are still
  honored as a fallback for older presets.
- Init is content, not scaffolding: authored once, debuggable in native, trusted
  in engine. Documented in the contract ("Content init hook (same in native and
  engine)"); EngineDemoPlayer carries an example `PRESET_INIT` (start at frame
  50, playing).
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `TOX/engine_presets/EngineDemoPlayer.tox`,
  `TOX/engine_hosts/EngineHost.v0.tox`, `docs/engine-room-preset-contract.md`,
  `CuryCue201_32820.toe`, `docs/changelog.md`.
- Migrations: none.

## [2026-06-11] EngineRoom: external frame authority for timeline presets

- Fixed a `Cook dependency loop` for any `AnimationTimeControl`-based preset run
  in the engine (reproduced with CireWheel). Root cause: natively the preset's
  internal time (`AnimationTimeControl/T/local/time`) follows the project's
  global timeline — an external cook-graph source that breaks the ATC's
  internal `frame -> T -> timeline1 -> merge1 -> frame` cycle. An isolated
  TouchEngine tox has no global clock, so the local time derives its frame from
  the ATC chain and self-references.
- Fix lives in the generic timeline scaffolding (`EngineTimelineSourceCallbacks`),
  not in any preset: `applyTimeline()` keeps the isolated tox's local time an
  independent frame source — a playing time COMP is left alone (already a
  source, self-advances), a stopped one is pinned to a held constant frame.
  Crucially it does NOT follow `rx_timeline.frame`: that channel is the engine's
  own frame echoed back by the room, not a command, so following it would chase
  the echo and freeze playback. Host control stays on the `seek_request` /
  `reset_request` counters. Native mode is untouched (global timeline authority).
  The timeline data-flow / frame-authority is now documented in the contract
  ("Frame authority and timeline data flow").
- Reverted the earlier cook-loop band-aids in `EngineRoomClass` (they were built
  on a wrong stale-DAT-wire premise): the slot host restart-on-loop recovery and
  the speculative stale DAT-input teardown. `_clearSlotDatInputs` is back to its
  repoint-to-EMPTY behavior; the legitimate multi-lane output, silent-black gate,
  and real DAT-input capability are kept.
- CireWheel and EngineDemoPlayer toxes re-exported so the new callback ships.
  Verified: CireWheel reaches `ready` on a slot with no cook-dependency-loop and
  `PROJ1_OUT` routed.
- Affected files: `SRC/CuryCue/EngineTimelineSourceCallbacks.py`,
  `SRC/CuryCue/EngineRoomClass.py`,
  `TOX/engine_presets/CireWheel.tox`, `TOX/engine_presets/EngineDemoPlayer.tox`,
  `CuryCue201_32820.toe`, `docs/changelog.md`,
  `docs/engine-room-preset-contract.md`.
- Migrations: none.

## [2026-06-11] EngineRoom: multiple TOP output lanes through the engine host

- The engine host now exposes one root `outTOP` per `ENGINE_CONTRACT` TOP
  output lane, named exactly like the lane (`lane_<name>_src ->
  lane_<name>_switch -> <name>`). Verified empirically: TouchEngine grows the
  matching Engine COMP connector at runtime, so lanes are created on demand
  without reloading the host. Lanes persist for the host process lifetime;
  `ClearPreset` and lanes a newer contract does not declare switch to BLACK,
  never stale content. Host status reports per-lane state in the `lanes` row.
- Removed the single-output scaffold (`loaded_OUT` / `OUTPUT_SWITCH` /
  `PROJ_OUT`) from `EngineHost.v0.tox` and `EngineHostClass`.
- `EngineRoomClass._topOutputConnector()` now matches slot connectors strictly
  by lane name. The old first-TOP fallback silently routed the main picture
  into undeclared lanes (e.g. an LED output showing the projector image); an
  unmatched lane now goes black with an `Engineiowarnings` entry instead.
- `EngineHostClass.LoadPreset()` destroys a stale comp that still owns the
  `loaded_preset` name before renaming a freshly loaded tox (the silent rename
  failure used to accumulate duplicate preset copies inside the host).
- EngineDemoPlayer demonstrates the contract with a second `LED_OUT` lane
  (inverted picture): both lanes verified end-to-end in engine mode by pixel
  sampling — projector normal, LED inverted, fade applied, timeline advancing.
- `ContentSystemBarV2` no longer rewires the timeline tray to an old hard-coded
  `comp2` input order. Row-pool sync stores the current Pool01 tray order, and
  runtime binding compacts the connected tray inputs: `EngineBadge` is
  disconnected for native/non-engine presets, and `EngineWindowIndicator` is
  disconnected for presets without an engine window, so hidden icons do not
  leave empty slots in the tray.
- Added the first DAT input lane for EngineRoom presets:
  `dat dat in 0 rx_dat getMyParameters`. EngineDemoPlayer now owns a
  user-rewirable outer `tx_dat`; the exported source reads `rx_dat` via
  `selectDAT('../tx_dat')`. In engine mode the room uses a per-slot
  `selectDAT -> convertDAT(how=table)` bridge before the Engine COMP DAT input,
  preserving table-shaped DAT arguments without hardcoding preset-specific
  sources.
- Fixed DAT input teardown on EngineRoom slot reuse. When a slot moves from a
  DAT-input preset to a preset that does not declare that input, the stale
  Engine COMP DAT connector is now disconnected; the per-slot bridge may stay
  fed by `EMPTY_TX_DAT`, but its output is no longer wired to the Engine COMP.
- Added a guarded release recovery for stuck EngineRoom hosts: if a slot still
  reports a `Cook dependency loop` after its owner/tox/route and DAT bridge are
  cleared, only that slot host is unloaded and reinitialized. Normal releases
  still keep the shared Engine process alive.
- Fixed the saved `EngineHost.v0.tox` root cooking state. The host tox had been
  saved with root cooking disabled, so `EngineHostClass` never compiled inside
  TouchEngine and the slot exported a stale empty status table from the old
  donor host. The saved host now starts with cooking enabled and reports the
  current contract status.
- Hardened EngineDemoPlayer timeline expressions for engine mode: source
  `Speed` accepts both `Speed` and legacy `PlayerSpeed` control channels, and
  `AnimationTimeControl.End` / `moviefilein1.index` use parent-local guarded
  lookups so first-cook missing control channels fall back instead of raising
  `NoneType.eval`.
- Added an operator-facing `Setup` page on `EngineRoom`: `Setuptarget` lists
  unconfigured `ContentPreset` entries from `FindContentPresets` (excluding
  service/template entries), `Setuprefresh` rebuilds the list, and
  `Setuppreset` runs the canonical `SetupPreset()` launcher for the selected
  preset instead of requiring a Python-console call.
- Removed the old timeline-player authoring macros from `EngineRoomBuilder`.
  `SetupPreset()` now installs only the generic EngineRoom service/gate shape,
  while per-preset `EngineRoom` page buttons add timeline, control, DAT, and
  extra TOP output capabilities as explicit additive actions.
- Reworked `SaveEngineTox` validation reporting: failures now write a grouped
  `ENGINE_VALIDATION` table on the preset and raise only a concise summary.
  The boundary scan no longer treats free-form textDAT shader/script bodies as
  reference tables; standalone tableDAT cells are scanned only when they are
  short reference tokens, so GLSL comments do not drown real source escapes.
- Documented in `docs/engine-room-preset-contract.md` (multi-lane output
  contract, per-lane host mechanics, DAT input bridge, transfer-cost note).
- Affected files: `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineIoClass.py`, `SRC/CuryCue/ContentSystemBarV2.py`,
  `TOX/engine_hosts/EngineHost.v0.tox`,
  `TOX/engine_presets/EngineDemoPlayer.tox`,
  `docs/engine-room-preset-contract.md`, `CuryCue201_32820.toe`,
  `docs/changelog.md`.
- Migrations: none. Verification: `/project1/Content/EngineRoom` reports no
  new errors or warnings; `slot01_HOST_STATUS` is `ready`, `contract_rows=6`,
  and `LED_OUT` / `PROJ1_OUT` are routed.

## [2026-06-10] EngineRoom: shared TouchEngine slot pool (experimental, disabled by default)

- Added the shared EngineRoom source set and host tox scaffold for the Phase 4
  upstream port: EngineRoom/EngineHost classes, Engine IO helpers, timeline
  bridge helpers, and `TOX/engine_hosts/EngineHost.v0.tox`.
- Imported `EngineDemoPlayer` from the donor player preset as the first
  timeline-player sample. It stays native by default, uses
  `SOURCE_VIDEO/countdown.mp4`, exposes `PROJ1_OUT`, and now keeps timeline
  control routed in native mode (`tx_timeline` / `tx_control` active while the
  preset is active or armed).
- Removed the old ad-hoc `src_Map` / `rx_image` default from the builder. The
  timeline-player profile now creates only the control/timeline sources it
  actually uses, and the builder records the current EngineDemoPlayer node
  layout/docking defaults instead of resurrecting the old experiment layout.
- Reworked `SaveEngineTox` validation around the source COMP boundary instead
  of hard-coded unsafe-name lists: resolved references may not escape above the
  preset source COMP; unresolved references are ignored; `/sys`, `/ui`, and
  `/local` system refs/clones are legal. TOP output lane names in `ENGINE_IO`
  now must match `PresetsRoutingTable`, and the retired `Mainoutput` parameter
  plus `PROJ_OUT`/`PROJ1_OUT` builder fallbacks were removed.
- EngineRoom runtime routing now follows the preset's declared `ENGINE_IO`
  TOP/out lanes instead of requiring every global `PresetsRoutingTable` lane.
  Missing/unselectable output lanes are written to `Engineiowarnings` and logged
  once per change instead of forcing `Enginestate=no_output`.
- Ported the donor EngineRoom preset lifecycle into `BasePresetContentClass`:
  when an armed preset runs in `Rendermode = engine_room`, the same-name inner
  source COMP stays parked while the outer preset requests/holds/releases a
  shared EngineRoom slot. Native mode keeps the existing source-cooking path.
- Slimmed `EngineHost.v0` to the generic contract path: loaded toxes now require
  `ENGINE_CONTRACT`, input receivers get runtime names from `Routeprefix`, and
  the old host-level map/params/timeline passthrough nodes were removed
  (`EngineHostParamsCallbacks.py` retired with them). Output-only contracts
  remain valid; missing required receivers fail with an explicit host status.
- `ENGINE_IO.source_op` is now treated as a setup default, not permanent wire
  ownership. Missing `tx_*` transmitters still get their initial source from
  `source_op`, but route changes no longer reconnect existing transmitter
  inputs, so user-authored `tx_control` / stream wiring survives native/engine
  mode switches. Save validation accepts an existing matching `tx_*` input or
  the declared setup default.
- `Apply Slot Count` now preserves existing `/project1/Content/EngineRoom`
  node positions and viewer states. Builder defaults are applied only when
  missing room/slot helper nodes are first created; existing room/slot/helper
  nodes are not visually micro-managed on rerun.
- Documented the system: `ADR/0022-shared-engine-room-for-content-presets.md`
  (decision), `docs/engine-room-preset-contract.md` (preset contract incl. the
  structural boundary-scan validation rule), and
  `docs/engine-preset-adaptation.md` (migration runbook).
- Affected files: `SRC/CuryCue/EngineRoomBuilder.py`,
  `SRC/CuryCue/EngineRoomClass.py`, `SRC/CuryCue/EngineIoClass.py`,
  `SRC/CuryCue/EngineTimelineClass.py`,
  `SRC/CuryCue/EngineTimelineSourceCallbacks.py`,
  `SRC/CuryCue/EngineHostClass.py`,
  `SRC/CuryCue/EngineHostParExecCallbacks.py`,
  `SRC/ContentClasses/BasePresetContentClass.py`, `TOX/engine_hosts/`,
  `TOX/engine_presets/EngineDemoPlayer.tox`,
  `ADR/0022-shared-engine-room-for-content-presets.md`,
  `docs/engine-room-preset-contract.md`, `docs/engine-preset-adaptation.md`,
  `CuryCue201_32820.toe`, `docs/changelog.md`.
- Migrations: none. Runtime checked on the demo player: engine mode reaches
  `ready` on a slot, the routed selector receives the slot output, and the
  inner source parks while the engine renders. The feature still ships
  disabled (`Slotcount = 0`, presets `Rendermode = native`); README coverage
  lands after further engine hardening.

## [2026-06-10] Content-bar mode ownership moved into the bar

- `ContentSystemBarV2` now owns its mode transitions via `SetMode(mode)` /
  deferred `ApplyOffMode()`: pooled-row show/hide/cleanup knowledge lives next
  to the row pool, transitions are deferred one frame so row force-cooks never
  run inside the content master's cook, and the bar container itself is never
  cook-gated (its service parexec lives inside; gating the host caused cook
  dependency loops). "Off" hides and gates the pooled rows instead.
- `ContentMasterBase.ApplyContentBarMode()` slimmed to mode resolution, legacy
  bar gating, and delegation to `SetMode()`; it reports success so the
  per-frame `EnsureContentBarMode()` guard retries until the bar extension is
  initialized (startup ordering safety). Removed the dead legacy-row branch
  and duplicated row-cleanup logic.
- Removed a stray line in `BasePresetContentClass.CheckContentComp()` that
  assigned `GetActivePresetNames()` (a master-class method that does not exist
  on presets) to the preset's own `Active` parameter in the malformed-preset
  error path.
- Affected files: `SRC/CuryCue/ContentSystemBarV2.py`,
  `SRC/ContentClasses/BaseContentMasterClass.py`,
  `SRC/ContentClasses/BasePresetContentClass.py`, `CuryCue201_32820.toe`,
  `docs/changelog.md`.
- Migrations: none.

## [2026-06-10] ContentSystemBarV2, manual preset release, content-loop optimizations

- Added `ContentSystemBarV2`, the fixed-pool show-mode content side bar
  (ADR 0021): 24 prebuilt pooled rows bound to active presets via
  `ContentUIModel`; activating content never creates or destroys UI operators
  on a cue frame (metrics DAT reports zero churn). Selected by the new
  `Contentbarmode` parameter (`v2` default / `off`) on `ServerShowModeSideUI`;
  the legacy replicator `ContentSystemBar` stays as cook-gated reference.
- Added engine-owned manual preset release: right-click a V2 row (or call
  `CuryCueClass.ReleaseContentPreset(path)`) to fade the preset's registered
  `Active` field to zero via `QClass.CancelByPath()` and a dedicated
  completion callback — without changing the current cue or triggering
  linked-cue behavior.
- Content-loop optimizations: `GetActivePresetOutputs()` writes compositor
  routing parameters only on real change; `BasePresetContentClass` caches the
  inner content COMP (`ResolveContentComp()`), running the full search only on
  cache miss; the dead per-frame `Autoopencontentcomp()` branch (hard-coded
  `/project1/VideoProjectorContent`, per-frame `ui.panes` access) is disabled.
- Affected files: `SRC/CuryCue/ContentSystemBarV2.py` (new),
  `SRC/CuryCue/QClass.py`, `SRC/CuryCue/CuryCueClass.py`,
  `SRC/ContentClasses/BaseContentMasterClass.py`,
  `SRC/ContentClasses/BasePresetContentClass.py`, `CuryCue201_32820.toe`
  (V2 container imported via .tox, `Contentbarmode` par), `README.md`,
  `ADR/0021-content-system-bar-performance-boundary.md`, `docs/changelog.md`.
- Migrations: none (no schema change).

## [2026-06-10] Versioned DB migrations and cue row colors

- Added a versioned schema-migration rail in `MysqlBase`: the database stamps
  its schema version in `PRAGMA user_version`; on connect, pending migrations
  run in order after an automatic online backup
  (`<db>.before_migrate_v<old>_<timestamp>.db`). Newer-than-code databases are
  left untouched with a loud warning. Documented in ADR 0019.
- Added cue row color labels (`cue.label_color`, migration 1): right-click a
  cue in Edit Mode to set None/Red/Amber/Green/Blue/Violet. Rows tint via a
  lister overlay in both cue lists; duplicating a cue copies its color. Pure
  UI metadata — never affects cue execution (ADR 0020).
- Live patch changes: hidden `label_color` column in both cue-lister
  `colDefine` tables, color items + checkmarks in the Edit Mode cue popup
  menu, and `Advancedcallbacks` enabled on both cue-list wrappers so the
  lister fires `onInitRow` for row tinting.
- Affected files: `SRC/CuryCue/MysqlBase.py`, `SRC/CuryCue/CuryCueClass.py`,
  `SRC/CuryCue/CuryCueConnector.py`, `SRC/CuryCue/CuryCueStructsDef.py`,
  `SRC/CuryCue/TableCueOutCallBack.py`, `SRC/CuryCue/CueListUICallbacks.py`,
  `SRC/CuryCue/CueListShowmodeUICallbacks.py`, `SRC/CuryCue/CuryCueUIClass.py`,
  `DB/structure.sql`, `DB/CuryCueSQLite.db`, `CuryCue201_32820.toe`,
  `README.md`, `ADR/0019-database-schema-versioning-and-migrations.md`,
  `ADR/0020-cue-row-color-ui-metadata.md`, `.gitignore`, `docs/changelog.md`.
- Migrations: automatic on first open — `ALTER TABLE cue ADD COLUMN
  label_color TEXT NOT NULL DEFAULT ''` with a `.before_migrate` backup
  written next to the database file.

## [2026-06-10] Direct-only cue update mode

- Added the `DirectOnly` cue execution mode on the existing `cue.update_mode`
  field. The cue list exposes it as a narrow editable `D` column after `||`:
  `0`/blank maps to `Stored`, `1` maps to `DirectOnly` (rendered as a small `D`
  icon). Direct cues execute only real stored `cue_float_data` rows, not
  inherited/derived values; existing `Stored` cues keep the previous behavior.
- Live patch changes in `CuryCue201_32820.toe`: new `update_mode` column in
  both cue-lister `listConfig/colDefine` tables and a `direct1` icon TOP in
  each `listConfig`.
- Affected files: `SRC/CuryCue/CuryCueClass.py`,
  `SRC/CuryCue/CuryCueStructsDef.py`, `SRC/CuryCue/InTableEditBase.py`,
  `SRC/CuryCue/TableCueOutCallBack.py`, `CuryCue201_32820.toe`, `README.md`,
  `ADR/0018-direct-only-cue-update-mode.md`, `docs/changelog.md`.
- Migrations: none (`update_mode` already exists; old databases keep working,
  `0`/blank values are treated as `Stored`).

## [2026-05-31] ADR Infrastructure Edge Coverage

- Added architecture decision records for operator menus, global hotkeys, output
  windows/mapping, and deprecated/archive code policy.
- Kept ADRs focused on system contracts and avoided documenting concrete content
  presets as architecture.
- Affected files: `ADR/0014-operator-menu-and-project-shortcuts.md`, `ADR/0015-global-hotkeys-and-command-routing.md`, `ADR/0016-output-windows-and-mapping-layer.md`, `ADR/0017-archive-and-deprecated-code-policy.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-05-31] ADR Runtime Coverage Expansion

- Added architecture decision records for cue fade lifecycle, export modes, UI
  lifecycle, DB write paths, fixture registration, show-control shortcuts,
  content side-panel contracts, and live verification workflow.
- Affected files: `ADR/0006-cue-execution-and-fade-lifecycle.md`, `ADR/0007-export-modes-and-active-field-rendering.md`, `ADR/0008-ui-architecture-and-mode-lifecycle.md`, `ADR/0009-database-write-paths-and-derived-cue-values.md`, `ADR/0010-fixture-registration-and-drag-drop-contract.md`, `ADR/0011-frame-bind-and-show-control-shortcuts.md`, `ADR/0012-content-preset-timeline-and-side-panel-contract.md`, `ADR/0013-operational-debugging-and-live-verification.md`, `docs/changelog.md`.
- Migrations: none.

## [2026-05-31] Project Governance Baseline

- Added agent operating rules for critical-infrastructure review, concise
  communication, mentor-style engineering judgment, changelog updates, and ADRs.
- Added initial architecture decision records for the cue engine, source/live
  DAT workflow, content routing, lister selection safety, and change governance.
- Affected files: `CLAUDE.md`, `docs/changelog.md`, `ADR/0001-core-cue-engine-and-sqlite-state.md`, `ADR/0002-source-mirrors-and-live-touchdesigner-dats.md`, `ADR/0003-content-preset-routing-and-cook-gating.md`, `ADR/0004-ui-mode-and-lister-selection-safety.md`, `ADR/0005-change-governance-for-critical-infrastructure.md`.
- Migrations: none.

## [2026-05-31] TD 2025 Lister Selection Guard

- Fixed cue selection sync after the TD 2025 upgrade so selecting `Blackout`
  Order 10 updates the current cue and releases active channel fades.
- Guarded hidden/non-cooking listers: selection state is written to
  `Selectedrows`, while visual `SelectRow()` calls run only when the widget is in
  a cooking parent chain.
- Fixed `UtilsClass.CheckParentCooking()` for TD 2025 parent traversal and
  ensured `cueSwitchBlock` is released with `try/finally`.
- Affected files: `SRC/CuryCue/UtilsClass.py`, `SRC/CuryCue/CuryCueUIClass.py`,
  `SRC/CuryCue/CueParListUICallbacks.py`, `CLAUDE.md`.
- Migrations: none.
