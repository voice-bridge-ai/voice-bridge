"""Shared vocabulary for per-utterance ("turn") events.

Every spoken phrase gets one globally unique `utt` id and moves through these stages.
Both call participants receive the same events, so each UI can show exactly who is
talking and where a phrase is in the pipeline.

    listening    -> the speaker is talking right now (voice detected)
    transcribing -> speaker paused; speech-to-text running
    translating  -> original text known; translating
    playing      -> translated audio is being delivered to the listener
    done         -> finished
    dropped      -> noise / nothing intelligible, discard the placeholder
"""

import itertools

LISTENING = "listening"
PARTIAL = "partial"          # live words while the speaker is still talking
TRANSCRIBING = "transcribing"
TRANSLATING = "translating"
PLAYING = "playing"
DONE = "done"
DROPPED = "dropped"

_counter = itertools.count(1)


def next_utt_id() -> int:
    return next(_counter)
