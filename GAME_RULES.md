# Online Game Rules

**Status:** Current product rules. Game code should follow this document; unresolved behavior should be clarified before implementation.

## Goal

Play a shared-screen music timeline game. Players listen to a track from its QR code, then place its hidden card in the correct chronological position in their collection.

## Players and setup

- The app opens on game setup. Seat count and target live in the setup sidebar; team names are assigned on the setup page. The sidebar also navigates to playlist management.
- A game has 1 to 5 player seats. A seat may represent one person or a team.
- Everyone plays together around one shared game screen. The active seat's timeline is prominent; the other seats' collections appear in their score cards.
- Each seat starts with an empty timeline.
- The setup sidebar defaults to 2 seats and a target of 8 cards, allows targets up to 15 cards, and stays fixed for the game and its restarts.
- The first seat is selected at random. After that, turns advance in a fixed circular order.
- The game uses cards from the tracklist selected in Catalog when the game starts. The selected tracklist stays fixed for that game and its restarts, even if the Catalog selection later changes.
- Cards must have a verified year and a Spotify track ID. A card's curated year is the value used to judge its position.

## Turn flow

1. The active seat sees one new card face down, with its QR code available to scan using a separate phone. The card's year and identifying details remain hidden.
2. The active seat listens to the track and drags the face-down card into its prominent timeline. The track is played by an external phone; players may replay it as often as they like, and the game neither controls nor tracks playback. With no cards in the timeline, there is only one possible position.
3. The active seat selects **Reveal card**. The card's year and details appear, and the game checks the placement.
4. If the placement is correct, the card is added to the seat's timeline in chronological order and is highlighted with a subtle green border.
5. If the placement is wrong, the attempted card stays in that seat's timeline at the chosen position with a subtle red outline and a red cross, but it is not added to the collection. Advancing to the next turn removes it; the accepted collection is unchanged.
6. Unless the game has ended, **Next team** advances to the next seat and shows that seat's timeline in chronological order before its turn begins. If no cards remain to draw, advancing ends the game without declaring a winner.
After each reveal in a multiplayer game, **Same team plays again** keeps the active seat for the next card. The team may choose this when it has correctly named the composer. The app does not check the guess; players agree whether naming the piece is also required. Otherwise, choose **Next team**. In a one-seat game, **Next turn** already keeps the sole seat active.

The green highlight on a correctly placed card remains while its reveal is showing and clears as soon as the next turn begins. A rejected card stays in the timeline with a subtle red outline and red cross until the next turn begins. If the correct reveal wins the game, the final card keeps the highlight on the completion screen.

The active seat's timeline is visible during placement so that the new card can be inserted between existing cards. Other seats' accepted and missed cards remain visible under their scores. Existing cards show their year and other revealed information; the new card remains hidden until reveal.

Click any revealed card on a visible timeline to flip it to its QR code. Click it again to return to the card details. This is a display-only action and does not change the card's place or game state. A wrongly placed revealed card can also be flipped to scan its QR code during that reveal.

After reveal, show the card details already used in the catalog UI: year, composer, title, period, genre, fun note, and recording information where available. The year should be the most visually prominent detail.

Keep the scan instruction and reveal result in one persistent status area above the active timeline. The status should always occupy the same space so the primary action buttons do not move between playing and revealed states.

## Placement and scoring

- A placement is correct when the new card's year is between the years of its immediate neighbors in the chosen position.
- The first card is always correctly placed because the timeline is empty.
- Equal years are allowed. A card can be placed before or after another card with the same year.
- A correct card increases that seat's collection by one. An incorrect card does not change its collection.
- There are no steals, swaps, or penalties.

## Winning

- The first seat to reach the selected target wins immediately after a correct reveal.
- No further turn is started after a winner is declared.
- The target is fixed for the game and its restarts; it cannot change during play.
- In a one-seat game, the same rules form a solo challenge. Reaching the target is the only success condition; there is no turn or card limit. The turn-advance control should read **Next turn** instead of **Next team**.
- An **End Game** button is available during an active game. After confirmation, it ends the game without declaring a winner and shows the results page. This also covers a player or team choosing to abandon the game.
- A **Restart Game** button is available during play and after the game ends. After confirmation, it starts a fresh shuffled game with the same seats and current target, clears all collections, scores, and attempt history, and randomly selects a new starting seat.

## Scores and results

- During play, show every seat's score together under the main action: name, accepted cards versus target, a small treble-clef staff, and compact won and lost card lists. Do not repeat the accepted count in the card lists.
- Keep the won and lost card lists under the staff so they stay with their score indicator. Use fixed-height or single-line lists on shorter screens to limit page scrolling.
- Each accepted card adds the next note in a fixed ascending C-major sequence, C4 to C6 for the 15-card maximum. Missed cards add no note. The notes are illustrative and imply no rhythm or audio.
- Use columns on wider screens and stack the score cards on narrow screens. Mark the seat whose turn is active.
- Record every reveal's seat, card, and correct or incorrect outcome, including rejected cards, so results can report both kinds of attempt.
- Every terminal outcome—a win, players ending the game, or the draw pile running out—shows a results page. For every seat, show the correct and missed counts, the final flippable timeline of correct cards, and the missed cards with year, title, composer, and available period or genre.
- Practice suggestions use the most common missed-card period, then genre. When there are no misses or no useful metadata, show general encouragement instead.
- Restart clears the score notes and attempt history along with the collections.

## Game states

The interface should make the current state and available action clear:

1. **Setup:** choose 1 to 5 seats and a target (default 8, maximum 15) in the sidebar, then assign team names on the setup page.
2. **Ready:** show the active seat and its prominent timeline, with other seats' collections in their score cards; offer the new card's QR code to scan with a separate phone.
3. **Placement:** allow insertion of the hidden card into the timeline.
4. **Revealed:** show the year and card details, plus an unmistakable correct or incorrect result.
5. **Complete:** show the winning seat and the results page.
6. **Ended:** show the results page when players choose **End Game** or the draw pile is exhausted, without naming a winner.

## Open design questions

There are no blocking rules questions. Technical details such as persistence, reconnection, and room management remain out of scope.

## Explicitly out of scope for the current implementation

- Account management, invitations, and room codes.
- Hosting, persistence, reconnection, and anti-cheat mechanisms.
- Audio playback inside the game.
- PDF or physical card export.