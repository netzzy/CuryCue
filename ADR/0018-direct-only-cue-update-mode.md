# 0018 Direct-only cue update mode

## Status

Accepted

## Context

CuryCue normally behaves like a lighting-console cue list: each cue may store
only changed parameters, while runtime execution uses a resolved cue state built
from previous cues and fixture defaults.

That is correct for strict score playback, but some show-control actions need a
different behavior: run only the parameters explicitly stored on the cue and
leave every other active parameter untouched.

The SQLite `cue` table already has `update_mode TEXT NOT NULL DEFAULT 'Stored'`.
Before this decision, live data used only `Stored`, and the field was loaded
but not used by cue execution or the cue list UI.

## Decision

Use `cue.update_mode` to select cue execution policy:

- `Stored`: current inherited/resolved cue behavior.
- `DirectOnly`: execute only cue parameters that are real stored
  `cue_float_data` rows, not derived inherited values.

Expose the mode in cue lists as a narrow editable `D` column after `||`.
The column stores/edits numeric values but renders as an icon:

- `0` or blank writes `Stored`.
- `1` writes `DirectOnly`.
- `Stored` displays an empty cell.
- `DirectOnly` displays a small `D` icon.

For v1, keep the existing fade lifecycle behavior in `RunCue()`, including the
global fader stop at cue start. Selective fader stopping for direct cues is a
future phase.

## Consequences

Existing cues remain `Stored`, so current cue-list behavior is unchanged until a
cue is explicitly marked direct.

Direct cues are useful as targeted actions, but they are intentionally less
deterministic than score cues because they depend on current runtime state for
all parameters they do not mention.
