# Dashboard styling: prototype comparison

## Goal
Make the read-only web dashboard ("find the failing tool call" task) measurably better
without committing to a visual identity. Color scheme, branding, and final taste are
left to the user.

## Prototypes

### A — Hand-rolled design tokens (`prototypes/a-tokens.html`)
- CSS variables for color/spacing/radius; dark mode via `prefers-color-scheme`;
  responsive grid (280px sidebar → stacked on mobile); system font stack.
- No external dependencies. Single 8.9 KB file.

### B — Pico.css via CDN (`prototypes/b-pico.html`)
- Semantic HTML styled by Pico v2. Dark mode built in. 6.0 KB HTML + 83 KB CSS from CDN.

## Measurements (1060-span session, desktop Chrome headless)

| Metric | A (tokens) | B (Pico) |
|---|---|---|
| Total bundle | 8.9 KB | 89 KB (6 + 83 CDN) |
| Lighthouse perf | 87 | 88 |
| Lighthouse a11y | 100 | 96 |
| LCP | 0.9 s | 1.4 s |
| TBT | 20 ms | 0 ms |
| CLS | 0.261 | 0.236 |
| axe-core violations | 1 (color-contrast) | 1 (color-contrast) |
| Task time: find failing tool call | 1.07 s | 1.14 s |
| External deps | none | CDN required |

Task: open default run, filter to "Failing (exit≠0)", confirm 4 failing tool calls visible.

## Recommendation

Ship **A (hand-rolled tokens)** as the default. Reasons measured, not guessed:

1. **Self-host / offline**: no CDN dependency; works air-gapped.
2. **Bundle**: 10× smaller (8.9 KB vs 89 KB).
3. **LCP**: 0.9 s vs 1.4 s (faster first paint).
4. **Accessibility**: Lighthouse a11y 100 vs 96; both have one color-contrast
   violation that is a token-tuning issue, fixable in either.
5. **Task time**: 1.07 s vs 1.14 s (marginally faster).

The remaining color-contrast violation and the final color scheme / branding are
left to the user. Both prototypes remain available at `/proto/a` and `/proto/b`.
EOF