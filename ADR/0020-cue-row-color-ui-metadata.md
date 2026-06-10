# 0020 Cue row color UI metadata

## Status

Accepted

## Context

The CuryCue score list needs operator-facing visual grouping without changing
cue execution. The cue table already stores execution metadata such as
`update_mode` and `frame_bind`, so adding visual metadata must be explicitly
kept out of playback/export paths.

## Decision

Store cue row color as `cue.label_color TEXT NOT NULL DEFAULT ''` (added by
schema migration 1, see ADR 0019).

Supported values are fixed tokens: empty string, `red`, `amber`, `green`,
`blue`, and `violet`. The Edit Mode cue right-click menu may update this field.
Cue list callbacks may use the token to tint rows.

`label_color` is UI metadata only. Color changes must refresh cue-list display
but must not call `RunCue()`, `SetInitCue()`, export fixture values, update cue
parameters, or alter resolved cue state.

## Consequences

Existing cues remain visually unchanged because the default is blank.

Duplicating a cue copies its color label. New blank cues start without a color.
Unknown color tokens should render as no color rather than failing.
