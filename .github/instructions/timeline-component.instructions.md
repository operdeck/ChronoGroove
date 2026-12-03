---
applyTo: "chrono_groove/timeline_component/**/*.{js,jsx,css,html}"
---

# Timeline Component Boundaries
- ALWAYS update relevant project documentation and agent instructions in the same change when frontend changes alter documented behavior, ownership, or workflows.

- Keep drag interaction in this component; keep game state, placement validation, scoring, and wins in Python.
- Revealed cards may flip locally between card details and QR presentation; this must not change Python game state.
- Render faces from the neutral payload only: `title`, `year`, `meta`, `note`, optional `question`, `qr_code` with `qr_face`, and optional `spotify_code`. Music cards scan with the QRSong QR on the question side and show the Spotify Code on the revealed face; news cards show their question there and put the source QR on the revealed card's flip side.
- Apply the green (correct) or red (incorrect) just-placed highlight only to the card ID and outcome passed by Python. The highlight is presentation state and must never influence placement validation or correctness.
- Only the new card is draggable. Existing cards are fixed and insertion slots are the drop targets.
- Send the chosen insertion index to Python with the Streamlit component API.
- Rebuild the checked-in runtime bundle with `npm ci && npm run build` from this directory after frontend changes.
- Verify drag/drop in the running app at desktop and mobile widths; do not treat compilation as interaction coverage.