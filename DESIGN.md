# DESIGN.md: Project Tracker (shadcn/ui Monochromatic)

Single source of truth for the Project Tracker frontend visual system. Inspired by [ui.shadcn.com](https://ui.shadcn.com/), using only white, black, and neutral gray across light and dark themes.

## 1. Design Philosophy
Minimal, calm, high-contrast SaaS interface built with **shadcn/ui** and **Tailwind CSS v4**.
No colorful accents, no gradients, no glassmorphism, and no decorative clutter. Hierarchy comes from typography, whitespace, subtle 1px borders, and restrained grayscale contrast.

## 2. Color Palette & Semantic Tokens

### Light Theme (default)
| Token | Value | Usage |
|---|---|---|
| `--background` | `#FFFFFF` | Page canvas |
| `--foreground` | `#171717` | Primary text |
| `--card` | `#FFFFFF` | Cards, panels, tables |
| `--card-foreground` | `#171717` | Text on cards |
| `--popover` | `#FFFFFF` | Dialogs, menus, dropdowns |
| `--popover-foreground` | `#171717` | Text in popovers |
| `--primary` | `#171717` | Primary button & active highlight |
| `--primary-foreground` | `#FFFFFF` | Text on primary button |
| `--secondary` | `#F3F3F3` | Subtle surfaces, hover, secondary badges |
| `--secondary-foreground` | `#171717` | Text on secondary surfaces |
| `--muted` | `#F3F3F3` | Muted backgrounds, table header, skeletons |
| `--muted-foreground` | `#737373` | Secondary/helper text, icons |
| `--accent` | `#F3F3F3` | Active navigation & row hover |
| `--accent-foreground` | `#171717` | Text on accent surface |
| `--destructive` | `#171717` | Destructive action (outlined/inverted monochrome) |
| `--destructive-foreground` | `#FFFFFF` | Text on solid destructive button |
| `--border` | `#E5E5E5` | Hairline borders and dividers |
| `--input` | `#E5E5E5` | Form control borders |
| `--ring` | `#171717` | Keyboard focus ring |

### Dark Theme (`.dark`)
| Token | Value | Usage |
|---|---|---|
| `--background` | `#090909` | Page canvas |
| `--foreground` | `#FAFAFA` | Primary text |
| `--card` | `#181818` | Cards, panels, tables |
| `--card-foreground` | `#FAFAFA` | Text on cards |
| `--popover` | `#181818` | Dialogs, menus, dropdowns |
| `--popover-foreground` | `#FAFAFA` | Text in popovers |
| `--primary` | `#FAFAFA` | Primary button & active highlight |
| `--primary-foreground` | `#171717` | Text on primary button |
| `--secondary` | `#272727` | Subtle surfaces, hover, secondary badges |
| `--secondary-foreground` | `#FAFAFA` | Text on secondary surfaces |
| `--muted` | `#272727` | Muted backgrounds, table header, skeletons |
| `--muted-foreground` | `#A3A3A3` | Secondary/helper text, icons |
| `--accent` | `#272727` | Active navigation & row hover |
| `--accent-foreground` | `#FAFAFA` | Text on accent surface |
| `--destructive` | `#FAFAFA` | Destructive action (outlined/inverted monochrome) |
| `--destructive-foreground` | `#171717` | Text on solid destructive button |
| `--border` | `#303030` | Hairline borders and dividers |
| `--input` | `#303030` | Form control borders |
| `--ring` | `#FAFAFA` | Keyboard focus ring |

### Grayscale Status & Chart Tokens
Statuses are always expressed as **text + icon/shape + neutral shade** (never color alone):
- **To do:** outline badge, muted text
- **In progress:** secondary filled badge, foreground text
- **QA:** dashed-border badge, foreground text (clearly distinct without color)
- **Done:** primary solid badge (inverted black/white)
- **Overdue:** high-contrast bordered badge with `AlertCircle` icon and `"Overdue"` text
- **Charts:** 4 neutral gray steps mapped to `--chart-1` through `--chart-4`.

## 3. Typography
- Font family: **Inter** (via `next/font/google`), system sans fallback.
- Monospace: system monospace stack used strictly for MCP keys, URLs, and JSON configs.
- Numeric data: `tabular-nums` for counts, percentages, and ISO dates.
- Scale:
  - Page title (`h1`): `24px` (`text-2xl`), `font-semibold`, `tracking-tight`
  - Section title (`h2`): `16px` (`text-base`), `font-semibold`
  - Card title (`h3`): `14px` (`text-sm`), `font-medium`
  - Body / table: `14px` (`text-sm`), `font-normal`
  - Meta / labels / badges: `12px`–`13px` (`text-xs`), `font-medium`

## 4. Spacing, Borders, and Radius
- Spacing follows an **8px-based grid** (`gap-2` 8px, `gap-4` 16px, `gap-6` 24px, `gap-8` 32px; compact inline controls use `4px`).
- Border radius: `8px` (`rounded-lg`) for buttons, inputs, and badges/cards; `10px`–`12px` (`rounded-xl`) for dialogs and main cards.
- Separation via `1px solid var(--border)`. Minimal or no drop shadows (only subtle elevation on dialogs, sheets, popovers, and dragged Kanban cards).

## 5. Components & Patterns
- **Buttons:** `default` (solid primary), `outline` (secondary), `ghost` (toolbar/nav), `link`, `destructive` (monochrome inverted with confirmation).
- **Inputs / Selects / Textarea:** `1px` `--input` border, subtle focus ring (`ring-1 ring-ring`), labels above fields, inline error messages below.
- **Cards:** `--card` surface, `1px` `--border`, balanced `p-4` / `p-6` padding.
- **Tables:** Sticky muted header, crisp horizontal dividers, subtle row hover, horizontal scroll wrapper on small screens.
- **Dialogs & Sheets:** Centered modal for create/edit/delete confirmations; side sheet for mobile navigation drawer.
- **Navigation:** Collapsible left sidebar on desktop (icon-only or full label), mobile drawer via top-bar menu button. Only role-authorized links are rendered.
- **Header:** Sticky top bar with sidebar toggle, breadcrumbs, theme toggle (Light/Dark persisted via `next-themes`), and user avatar dropdown with logout.
- **Icons:** `lucide-react`, stroke width `1.75`, sized `16px` inline and `18px` in navigation.

## 6. Responsive Rules
- Desktop (`>=1024px`): Collapsible fixed sidebar (`240px` expanded / `64px` collapsed), multi-column Dashboard grids, full tables, 4-column Kanban.
- Tablet (`768px–1023px`): Adaptive 2-column grids, scrollable tables/Kanban.
- Mobile (`<768px`): Sidebar collapses to Sheet drawer; header stays compact; touch targets `>=40px–44px`; zero page-level horizontal overflow.

## 7. Hover, Focus, and Motion
- Subtle background transitions (`transition-colors duration-150`).
- Keyboard focus always visible via `focus-visible:ring-2 focus-visible:ring-ring`.
- Respect `prefers-reduced-motion`. No decorative animations.
