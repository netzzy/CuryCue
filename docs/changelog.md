# Changelog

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
