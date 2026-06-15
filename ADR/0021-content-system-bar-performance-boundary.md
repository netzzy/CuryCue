# ADR 0021: Content System Bar Performance Boundary

Status: Accepted

## Context

Cue execution and content-preset activation share the same TouchDesigner main
thread as show-mode UI. Any synchronous operator creation, operator deletion,
broad expression rebind, or heavy panel initialization on a cue frame can
produce visible stutter, even when the activated content preset is itself
light.

The legacy `ContentSystemBar` sat on the hot path from content activation:
`ContentMasterBase.Update()` ran every frame, and an active-module change
pulsed `replicator1.recreateall`, destroying and recreating full
statusbar/timeline operator trees in the same frame as the cue.

## Decision

Do not let cue execution or content activation synchronously create, destroy,
clone, or fully recreate UI operators.

Replace the replicator rebuild model with `ContentSystemBarV2`, based on three
layers:

1. `ContentUIModel` — a lightweight state DAT owned by the bar. Records active
   content modules and their UI-facing state (path, display name, armed/active
   state, output and timeline availability, panel/waveform paths). Content
   updates write this model; they never rebuild UI.
2. `ContentSystemBarV2` — a fixed operator graph reading the model. It owns a
   prebuilt pool of `ContentModuleStatusbarPool##` rows (24 by default). Rows
   are bound, unbound, shown, hidden, and cook-gated — never created or
   destroyed during cue activation. Updates are coalesced and scheduled
   outside the cue frame (`run(delayFrames=1)`).
3. Timeline / preset inspector behavior is bound per visible row at bind time
   with constant paths; per-frame row expressions must not call parent
   extension helpers.

Mode selection: `ServerShowModeSideUI.par.Contentbarmode` is `v2` (default) or
`off`. `ContentMasterBase.PushActiveToContentBar()` routes active-module
updates to V2 unless the mode is `off`, and applies cook-gating so inactive
bars and rows do not keep cooking. The legacy `ContentSystemBar` remains in
the patch as cook-gated historical reference only; new content-widget behavior
is implemented on V2.

Manual release: right-click on a bound row calls
`ContentSystemBarV2.ReleasePresetFor()`, which delegates to
`CuryCueClass.ReleaseContentPreset()`. CuryCue cancels only that preset's
`Active` evaluator (`QClass.CancelByPath()`), fades the field to zero with the
field's own fade (fixture `fade_default`, then `1.0` fallback), and completes
through a dedicated callback that does not trigger linked-cue behavior. The UI
never writes preset parameters directly.

Manual release is allowed only for presets whose `Active` field was last
touched by a `DirectOnly` cue (ADR 0018). `RunCue()` stamps
`ACTIVE_FIELDS.loaded_by_direct` on every field the cue touches;
`ReleaseContentPreset()` denies the release (with a `ui.status` message) when
the flag is not set. The flag is provenance, not persistent state:
`UpdateFromDb()` rebuilds active fields, so after a database reload an active
preset is not releasable by right-click until a direct cue touches it again.
Presets armed manually (outside cue execution) are likewise not releasable.
Both are intentional safe defaults for show operation.

## Required User-Facing Capabilities

- list active content modules that have routed outputs
- show preset display name and active/armed state
- embed the preset's own panel UI for visible rows (`PRESET_UI` when present,
  otherwise the inner same-name content panel; see ADR 0023)
- display timeline length, current frame/time, and play state when the preset
  has `AnimationTimeControl`; tolerate presets without timelines, waveform
  TOPs, or custom panels
- provide rewind, play/stop, and cursor/scrub actions when a timeline exists
- keep content routing and output compositing as runtime truth, independent
  from side-panel visibility

## Consequences

Content activation becomes a runtime state change, not a UI construction
event. The side UI becomes eventually consistent with content state by one or
more frames; cue execution and output routing remain immediate.

The bar's `metrics` DAT must keep reporting `operator_create_on_update = 0`
and `operator_destroy_on_update = 0`. When a row becomes inactive, it clears
its display/border state and cooks once before `allowCooking` is disabled, so
stale panel renders do not leak into the parent UI.

Source mirrors (`SRC/ContentClasses/BaseContentMasterClass.py`,
`SRC/CuryCue/ContentSystemBarV2.py`) must be updated together with live TD
DATs; otherwise a future source-to-live sync can reintroduce the synchronous
rebuild path.

## Verification Notes

With V2 enabled: toggle light presets from cues and confirm no visible
stutter; activate several presets in quick succession and confirm one
coalesced UI refresh; right-click a row and verify only that preset's `Active`
fades to zero without changing the current cue; test a preset without
`AnimationTimeControl`; run scoped error checks on `/project1/CuryCue`,
`/project1/Content`, and the V2 container.
