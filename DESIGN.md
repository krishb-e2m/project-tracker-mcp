# DESIGN.md: Project Tracker

One source of truth for the frontend. If a design skill disagrees with this file, this file wins.

## 1. Who and what
A working tool for a software studio: interns, engineers and an admin checking what is due, what is waiting for review and who owns it. People open it many times a day. It should feel like a well-made internal tool, not a marketing page.

Priorities, in order: scan speed, clear status, obvious next action, calm appearance.

## 2. Colour (light theme only)
| Token | Value | Use |
|---|---|---|
| --canvas | #F3F4F2 | page background |
| --surface | #FFFFFF | tables, cards, forms |
| --ink | #1B1F1D | main text |
| --ink-muted | #58605B | secondary text |
| --line | #D5D9D4 | borders and dividers |
| --line-strong | #858D87 | input borders |
| --accent | #1F4E79 | links, primary button, focus ring, current nav |
| --todo | #555D66 | To do |
| --progress | #0E6A70 | In progress |
| --qa | #855300 | QA (waiting for approval) |
| --done | #2F6A32 | Done |
| --danger | #A8261E | overdue and delete only |

Colour carries meaning. Do not use status colours as decoration. Status is always a word, with colour as support.

## 3. Type
- IBM Plex Sans (400, 500, 600) through next/font, with a system fallback.
- Sizes: 13 meta, 14 table and body, 16 section title, 22 page title. Nothing larger.
- Tabular numbers for dates and counts.
- Sentence case everywhere. No all-caps labels, no letter-spaced headings.

## 4. Layout and shape
- Spacing scale: 4, 8, 12, 16, 24, 32.
- Desktop: narrow left sidebar for navigation, content left-aligned, using the full width.
- Phone: top bar with a menu; tables scroll inside their own box.
- Radius: 4px on controls and cards, 6px on dialogs.
- Separate with 1px borders. A shadow only on dialogs and menus.
- Table rows about 40px high. Touch targets at least 44px on phones.

## 5. Components
- **Table:** the main view. Sticky header, row hover, title column widest, owner and date aligned.
- **Kanban:** To do, In progress, QA, Done. Plain column headers with counts. Compact cards: title, then client and project, then owner and due date.
- **Review queue:** list of tasks waiting for the signed-in user, with Approve and Send back.
- **Buttons:** one primary per area. Secondary is outlined. Delete is danger-coloured and always confirmed.
- **Forms:** label above field, error below field, in a side panel or compact section, not a giant card.
- **Empty states:** one sentence saying why it is empty, plus the action if there is one.
- **Loading:** quiet skeleton rows. **Errors:** say what failed and offer Retry.

## 6. Writing
Short, specific, plain. "Send to QA", "Approve", "Send back", "3 tasks waiting for your review".
No welcome banners, slogans, "seamless", "effortless" or exclamation marks.

## 7. Never use
- Purple, violet or indigo themes; gradients; gradient text; glows; glass blur
- Cream background with terracotta accent; black with neon accent
- Emoji as icons; sparkle or magic-wand icons
- Hero sections, stat-card rows with big numbers, decorative charts
- Card inside card; coloured left-border stripes on cards
- Large rounded corners, pill buttons everywhere, heavy shadows
- Centred layouts for data screens; monospace used for style
- Animation beyond 150ms feedback; honour reduced motion

## 8. Check before finishing
- Contrast meets WCAG AA; keyboard focus always visible; inputs labelled.
- No page-level sideways scroll at 360px.
- Every screen checked for every role, with long names, empty lists and errors.
- Removing all colour still leaves status and overdue understandable.
