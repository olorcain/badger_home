# Piranha Attack

Stand your ground in a swamp canoe at dusk and swat leaping piranhas back into the water with your oar.

## How to play

Piranhas circle the canoe and leap at you from the left or right. Watch the
water: a fin glides in, then ripples, bubbles and a flashing `!` warn you just
before a piranha jumps.

| Action | Universe 2026 badge | Universe 2025 badge |
| --- | --- | --- |
| Swing oar left | Left | A |
| Swing oar right | Right | C |
| Dodge (duck) | Down or Select | B or Down |
| Start / restart | Select | B |

- A swing that connects knocks the piranha into the water for good and scores a
  point.
- Ducking lets a piranha sail over the canoe. It swims around on the other side,
  then jumps back from that side.
- Every swing or dodge must finish before you can start another, so you can't
  swing both ways at once.
- Three bites and the game is over. Your best score is saved on the badge.

## Compatibility

The same app runs on both badges. `compat.py` detects the Universe 2026 runtime
(capacitive pads and runtime globals) and otherwise falls back to the Universe
2025 Badgeware API and its physical A/B/C/Up/Down buttons. No Wi-Fi, extra
hardware or `secrets.py` values are needed.
