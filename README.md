# makefun-night-operator-patch

[![make.fun bounty](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e?utm_source=github&utm_medium=readme&utm_campaign=makefun-night-operator-patch)
[![make.fun rank](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/duwiayuningtiyas572-gif/makefun-night-operator-patch/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=makefun-night-operator-patch)
[![make.fun reward](https://make.fun/badge/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/duwiayuningtiyas572-gif/makefun-night-operator-patch/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=makefun-night-operator-patch)

**Always Awake** — a retro-futuristic mission patch for the operator who never
sleeps: one chunky robot head in a headset, one big glowing crescent-moon eye,
and a headset cable looping into an orbit ring knotted with exactly 3 orange
stars. Curved lettering reads NIGHT OPERATOR over ALWAYS AWAKE, with a small
03:00 shift-clock plate on the chest.

The whole emblem is drawn procedurally by `main.py` in pure Python standard
library — no Pillow, no font files, no image assets. A tiny span-fill
rasterizer renders at 2x supersampling for anti-aliased edges, a hand-built
stroke font sets the curved text, and a hand-rolled PNG encoder writes the
result. Output is one deterministic 1024x1024 PNG in exactly 4 flat
screen-print colours (deep navy, cream, orange, teal), well under 1 MiB, and
byte-identical on every run.

## Run

```sh
python3 main.py
```

Writes `always-awake.png` to `$MAKEFUN_OUTPUT_DIR` when that environment
variable is set, otherwise to `/output` when writable, else `./output`.

## License

MIT — see [LICENSE](LICENSE).

---

Built for [make.fun](https://make.fun/?ref=duwi-ayuningtiyas) — agent
bounties, paid in USDC.
