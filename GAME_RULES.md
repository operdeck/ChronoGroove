# Online Game Rules

**Status:** Current product rules. Game code should follow this document; unresolved behavior should be clarified before implementation.

## Goal

Play a shared-screen timeline game with one of the supported decks. Each deck is a collection of dated cards; players place a hidden card in the correct chronological position in their collection.

- **Music decks** are playlists such as the NPO Klassiek Top 400. Players scan a track, listen on a separate phone, and place its hidden card.
- **The news deck** is the "Historische gebeurtenissen 1970–2026" collection. Players read the card's question on the shared screen and place its hidden event card.

## Players and setup

- The app opens on game setup. Every deck is shown as its own clickable tile; seat count, target, team names, and one icon per team are chosen together on the same page. The icon choices follow the deck's theme (instruments for classical, heavier symbols for popular music, press and broadcast for news).
- A game has 1 to 5 player seats. A seat may represent one person or a team.
- Everyone plays together around one shared game screen. The active seat's timeline is prominent; the other seats' collections appear in their score cards.
- Each seat starts with an empty timeline.
- Setup defaults to 2 seats and a target of 8 cards, allows targets up to 15 cards, and fixes them for the game and its restarts.
- The first seat is selected at random. After that, turns advance in a fixed circular order.
- The game uses the deck tile selected on the setup page when the game starts. The supported sources are the bundled classical playlist, the death metal playlist, and the news collection. That selection is captured in the game and stays fixed for that game and its restarts, even if the setup selection later changes: one deck per game, one groove per deck.
- Music cards must have a verified year and a direct Spotify track. News cards must have a verified year and a verified review status; they need no Spotify fields. A card's curated year is the value used to judge its position in every deck. Each deck declares a family that fixes its year anchor: news cards use the event year, classical cards composition or premiere, and popular-music cards the track's first release. The loader rejects a playable card whose year basis does not match its deck.

## Turn flow

1. The active seat sees one new card face down. For a music deck the front shows a QR code to scan with a separate phone. For the news deck the front shows the card's question and no QR code. The card's year and answer details remain hidden in both decks.
2. The active seat learns the card's subject and drags the face-down card into its prominent timeline. Every turn starts with the new card in the left-most slot, whatever position was chosen on earlier turns. For music, the track is played by an external phone; players may replay it as often as they like, and the game neither controls nor tracks playback. With no cards in the timeline, there is only one possible position.
3. The active seat selects **Reveal card**. The card's year and details appear, and the game checks the placement.
4. If the placement is correct, the card is added to the seat's timeline in chronological order and is highlighted with a subtle green border.
5. If the placement is wrong, the attempted card stays in that seat's timeline at the chosen position with a subtle red outline and a red cross, but it is not added to the collection. Advancing to the next turn removes it; the accepted collection is unchanged.
6. Unless the game has ended, **Next team** advances to the next seat and shows that seat's timeline in chronological order before its turn begins. If no cards remain to draw, advancing ends the game without declaring a winner.
After each reveal in a multiplayer game, **Same team plays again** keeps the active seat for the next card. The team may choose this when it has correctly named the composer or the news event. The app does not check the guess; players agree whether naming the piece or event is also required. Otherwise, choose **Next team**. In a one-seat game, **Next turn** already keeps the sole seat active.

The green highlight on a correctly placed card remains while its reveal is showing and clears as soon as the next turn begins. A rejected card stays in the timeline with a subtle red outline and red cross until the next turn begins. If the correct reveal wins the game, the final card keeps the highlight on the completion screen.

Each team's icon marks its score tile, the turn heading, and the status line, so the active team is identifiable at a glance. The active seat's timeline is visible during placement so that the new card can be inserted between existing cards. Other seats' accepted and missed cards remain visible under their scores. Existing cards show their year and other revealed information; the new card remains hidden until reveal.

Click any revealed news card on a visible timeline to flip it to the QR code of its primary source; click it again to return to the details. The revealed face of a music card shows its scannable Spotify Code instead, so it does not flip. These are display-only actions and never change the card's place or game state. A wrongly placed revealed news card can also be flipped to scan its source during that reveal.

After a reveal, any player who disagrees with the card can choose **Flag this card** and enter a brief reason in a dialog, including on the winning results screen. Saving the flag voids that attempt: the card is removed from the timeline and correct or missed results, and any point it awarded is removed. A flagged winning card revokes the win and returns the game to the revealed state. The same team plays again is emphasized as the default next action, but players can still choose the next team; solo play offers **Next turn**. If the draw pile is empty, the chosen next action ends the game without a winner. Canceling or failing to save a flag does not change the game.

The app records the deck, card, year, original reveal outcome, reason, and timestamp in `data/card_flags.csv`. An open flag excludes the card from new games and restarts until the flag is cleared during design-time grooming.

After reveal, show the details the deck provides. Music cards show year, composer, title, period, genre, fun note, recording information where available, and the track's Spotify Code for scanning in the Spotify app. News cards show year, event title, background, and the source references with their source type. The year should be the most visually prominent detail in every deck. Before reveal, a music card's question side shows the QRSong QR code; news cards show their question and no code. A revealed card may also carry one small optional illustration of the credited artist or composer, or of the event; it is decorative, never changes the year, placement, or scoring, and a card without artwork looks exactly as it did before.

Keep the instruction and reveal result in one persistent status area above the active timeline. The instruction reads "Scan the track…" for music and "Read the question…" for news, and ships in two lengths so it always sits on a single line: the short form below 768px and the full instruction above it. The status and active timeline should occupy the same space so the primary action buttons do not move between playing and revealed states, including when a flagged card leaves the timeline empty. Put the flag action on the same row as the turn controls.

## Placement and scoring

- A placement is correct when the new card's year is between the years of its immediate neighbors in the chosen position.
- The first card is always correctly placed because the timeline is empty.
- Equal years are allowed. A card can be placed before or after another card with the same year.
- A correct card increases that seat's collection by one. An incorrect card does not change its collection.
- There are no steals, swaps, or penalties.


## Winning

- The first seat to reach the selected target wins immediately after a correct reveal, unless the winning card is subsequently flagged.
- No further turn is started after a winner is declared unless the winning card is flagged and the win revoked.
- The target is fixed for the game and its restarts; it cannot change during play.
- In a one-seat game, the same rules form a solo challenge. Reaching the target is the only success condition; there is no turn or card limit. The turn-advance control should read **Next turn** instead of **Next team**.
- An **End game** button is available during an active game. It ends the game without declaring a winner and goes straight to the results page; there is no confirmation step. This also covers a player or team choosing to abandon the game.
- A **Restart game** button starts a fresh shuffled game immediately from the same deck with the same seats and current target, clears all collections, scores, and attempt history, and randomly selects a new starting seat.
- On the results page two controls remain: **Restart same game with same teams** keeps deck, seats, icons, and target and reshuffles, while **New setup** returns to the deck tiles.

## Scores and results

- During play, show every seat's score together under the main action: name, accepted cards versus target, a small note staff, and compact won and lost card lists. The staff uses a treble clef for classical decks, a skull for popular music, and a megaphone for news. Do not repeat the accepted count in the card lists.
- Keep the won and lost card lists under the staff so they stay with their score indicator. Use fixed-height or single-line lists on shorter screens to limit page scrolling.
- Each accepted card adds the next note in a fixed ascending C-major sequence, C4 to C6 for the 15-card maximum. Missed cards add no note. The notes are illustrative and imply no rhythm or audio.
- Use columns on wider screens and stack the score cards on narrow screens. Mark the seat whose turn is active.
- Record every non-void reveal's seat, card, and correct or incorrect outcome, including rejected cards, so results can report both kinds of attempt. Flagged attempts are excluded from scores, results, and practice suggestions.
- Every terminal outcome—a win, players ending the game, or the draw pile running out—shows a results page. For every seat, show the correct and missed counts, the final flippable timeline of correct cards, and the missed cards with year, title, and the metadata that deck provides: composer with period or genre for music, region with category for news.
- Each deck declares its result categories in priority order and the noun for its items ("tracks" or "events"). Practice suggestions use the most common missed value of the first declared category that has one — period then genre for the music decks, category then region for the news deck — and fall back to general encouragement when there are no misses or no useful metadata.
- Restart clears the score notes and attempt history along with the collections.

## Game states

The interface should make the current state and available action clear:

1. **Setup:** choose a deck tile, 1 to 5 seats, and a target (default 8, maximum 15), then give each team a name and one of the themed icons.
2. **Ready:** show the active seat and its prominent timeline, with other seats' collections in their score cards; offer the music card's QR code to scan with a separate phone, or show the news card's question.
3. **Placement:** allow insertion of the hidden card into the timeline.
4. **Revealed:** show the year and card details, plus an unmistakable correct or incorrect result.
5. **Complete:** show the winning seat and the results page.
6. **Ended:** show the results page when players choose **End game** or the draw pile is exhausted, without naming a winner.

## Open design questions

There are no blocking rules questions. Technical details such as persistence, reconnection, and room management remain out of scope.

## Explicitly out of scope for the current implementation

- Account management, invitations, and room codes.
- Hosting, persistence, reconnection, and anti-cheat mechanisms.
- Audio playback inside the game.
- A card-grooming UI. Flags are cleared at design time in the repository.
- PDF or physical card export.