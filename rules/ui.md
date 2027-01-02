---
paths:
  - "**/*.{html,css,js,jsx,ts,tsx,vue,svelte}"
---

# UI Rules

Every new screen and redesign follows all of them. Where a project has a shared helper for one (dropdown, dialog, toast, help button), use it. If not, build one once. A project's own UI doc wins. Layout rules (UI 19, 21, 23 and 28) are measured in the browser before the user sees them. Before its PR use each change on a screen as a person would: press it twice, press it while the page loads, let a request fail and open something that is gone.
- **UI 1. Close (x) button** on every card, panel and message that can be dismissed.
- **UI 2. Undo after every change** (label, delete, discard, remove, archive), offered in the message. Messages also get an x. Undo restores the whole screen, not just the data: counts, progress bars, status lines, badges and buttons go back too. Every new Undo is checked by clicking it in the browser and looking at the whole screen afterwards.
- **UI 3. Edit button** on most things that hold data. Edit in place or in a layered dialog, not by navigating away.
- **UI 4. Delete + Restore** pairs: soft delete first (Recently Deleted with Restore), permanent delete as a separate, confirmed step. Every delete asks for the name, shown faintly in the box, even when it can be restored, and keeps 7 days with Restore.
- **UI 5. History / change logs** for anything that changes.
- **UI 6. Progress: "N / M" plus a progress bar** for queues and multi-step work.
- **UI 7. Counts as badges** on tabs and sections.
- **UI 8. Confirm destructive or risky actions** in a dialog, safe choice focused, colour by meaning (red delete, amber warning).
- **UI 9. Colours with meaning:** green good, red for deleting, amber review or warning, a colour per tab, and tab icons always in their tab's colour. Purple is what a person drew. A result is green only when every part was looked at and is fine. A problem that was seen stays amber. Anything else is grey and says how much was seen ("1 of 4 Sides Seen"). A card that asks a question gets it as its title, with an icon.
- **UI 10. Horizontal layouts:** horizontal first: side-by-side columns, rows of tiles, compact cards. No long vertical stacks or big empty gaps. Artifacts and diagrams too: wider than tall.
- **UI 11. Navigation for long lists:** pagination, Prev / Next, "go to N" and search instead of endless scrolling. One-at-a-time screens get list chips such as To Do / Done and "N / M", with no Skip or Not Sure buttons: more buttons confuse workers.
- **UI 12. Always-visible primary actions:** sticky dialog footers, Save never off-screen.
- **UI 13. Freshness shown precisely:** "Updated 0 s Ago / 12 s Ago / 3 Min Ago", whole seconds, never a vague "Just Now". Amber when stale, plus "Can't Reach the Server" with Try Again after 2 minutes. The text sits in a fixed-width spot so ticking never moves other buttons.
- **UI 14. Refresh everywhere:** lists reload after every change, with one universal Refresh button.
- **UI 15. Accessibility by default:** 44 px targets, focus moves into and out of dialogs, Escape closes, aria names on icon buttons, colour never alone.
- **UI 16. Plain words for workers**, technical detail behind Details. Title Case labels. Labels before a choice group end with a colon ("Then:").
- **UI 17. Every dropdown is a search dropdown**, never a native `<select>` or `datalist`:
  - Closed, it shows the current choice. Clicked, the same box becomes a search box holding that choice, selected so typing replaces it, with the list below.
  - Keep the list's own order. Show 5 rows with a scrollbar, or 3 when even the larger side is short, opening upwards when there is no room below.
  - On opening, centre and highlight the current choice with a ✓ at the start of its row. Typing filters and starts at the first match. ↑ ↓ Enter Esc work.
  - The list may be wider than its box (up to 480 px). Otherwise names end in "…" with the full name on hover.
  - Clicking the box again closes it, keeping the choice. The list floats above the page (position fixed), so nothing cuts it off, and it follows the box on scroll.
- **UI 18. Centred lists match the scrollbar:** a centred list pads its left side by the scrollbar's measured width, re-measured on open and on every filter. Never a fixed `scrollbar-gutter: both-edges`.
- **UI 19. Dialog spacing:** a 16 px gap between title and first item, and the X never touches a scrollbar. Only the body scrolls, the scrollbar runs along the dialog's edge with the same gap to the rows as on the left, and lists inside a dialog never get their own scroll box. Check with a long list before showing the user.
- **UI 20. Explanations behind a ?:** no paragraph of tips inside a dialog, card or bar. Put it behind a ? button beside the label or title it explains, never inside the `<label>`.
- **UI 21. Alignment:** related controls share one edge. Switches and checkboxes sit on the same left edge as the fields above them. A number box with a unit is about 90 px and sits against its unit. A text box and its button are the same height with bottoms in line. Visible gaps are even.
- **UI 22. Edits show live:** any editable dialog or card reflects what you type or pick on the thing it edits at once. Saving only makes it stick. No separate preview step, no debounce you can notice.
- **UI 23. No clutter in bars and panels:** a bar stays one line at 1500 px. Several choices of one kind are a joined segmented control, not separate pills. Warnings that don't block are one small amber button with a count that opens a compact list, never stacked banners. A map key is a few words per entry, details on hover. Control pages: a wide status strip on top, working cards side by side.
- **UI 24. Thumbnails:** a small upright copy for the screen. The original never changes, and pressing it opens the original. It shows that photo on a one-photo screen, the subject's newest on a current-state screen, and the newest at that moment on a past event. Several sides of a subject show each side's newest from the last 7 days. With no photo, show a same-size placeholder, never a broken image.
- **UI 25. Plain UI terms in plans:** card, modal (any blocking dialog), toast (short self-closing message), badge (count on a tab), chip, segmented control, empty state, progress bar (how far) versus loader (something is happening). Don't use tool names or food-named icons.
- **UI 26. Errors say what is missing:** exactly what to do ("Label Leaves 1, 2, 3 First"), never "Something went wrong" for a check a person can fix.
- **UI 27. Toast wording:** a short Title Case headline with any detail in brackets: "Discarded (Nothing Was Saved)". Errors are different: a Title Case headline ("Could Not Save") with the reason on its own line as a plain sentence, no brackets.
- **UI 28. Room for words:** a box that holds words is sized in `rem`, so it grows with them. Decoration gives way before words do. A number never breaks into two lines.
- **UI 29. Slanted stripes and lines** are SVG, never a CSS gradient.
- **UI 30. Nothing from before stays pressable:** while the next item loads and when it can't be opened, the one before takes no press. Only its Undo (UI 2) still works. The page says what it could not open and where to go.
