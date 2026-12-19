# Terminal interfaces comparison

Two prototypes over the normalized store.

## (a) One-shot: `ao view <run-id>`
- Prints a redacted span tree via rich. Supports `--kind` and `--errors` filters.
- Render time: 0.195s for 1060 spans (largest local session). No extra deps
  beyond rich (already required).

## (b) Live: `ao watch <run-id> --seconds N`
- rich.live table that polls the store every 0.5s and streams new spans.
- No textual dependency; works over SSH and in CI.

## Observed
- Latency: one-shot 0.195s / 1060 spans (~0.18ms/span). Live adds ~0.5s
  polling delay and continuous CPU.
- Task time ("find the failing tool call"): one-shot prints all spans at once,
  easy to grep/scroll; live view caps at last 40 rows, so a failing call that
  scrolled off requires re-running with `--errors`. One-shot wins for diagnosis.
- Operational simplicity: one-shot has no loop, no terminal control, no cleanup.
  Live needs a stop condition and can leave the terminal in a bad state on crash.

## Recommendation
Ship the one-shot `ao view` first. It is faster to render, simpler to operate,
and better for the diagnostic task. Keep `watch` as an optional follow mode for
long-running sessions, gated behind an explicit `--follow` flag. Leave final UX
(color scheme, keybindings, pager integration) to the user.
EOF