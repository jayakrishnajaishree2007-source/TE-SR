# TE-SR console design system

Both apps (the console in `frontend/` and the traffic generator in
`traffic-generator/`) share one visual language. When adding a page or panel,
reach for these pieces instead of hand-rolling new colours and sizes.

## Tokens

Defined as CSS variables in `src/index.css` and mapped in `tailwind.config.js`.

| Token | Use |
| --- | --- |
| `bg-canvas` | App background |
| `bg-surface`, `bg-surface-2`, `bg-surface-3` | Cards, inset wells, hover/active fills |
| `border-line`, `border-line-strong` | Card borders, input borders |
| `brand-*` | The single accent colour (buttons, active nav, focus rings). `indigo-*` and `violet-*` are aliased to it. |
| emerald / amber / rose / sky | Status only: healthy, warning, critical, informational |

Type: Inter for UI text, JetBrains Mono for numbers, IDs and code (both bundled
via `@fontsource`, so the lab works offline). Sizes: `text-2xs` (11px) for
labels, `text-xs`/`text-sm` for body, `text-2xl` for page titles. Font weights
are capped at 600–700.

## Component classes (`src/index.css`)

- `.card`, `.card-header`, `.card-title`, `.card-body`
- `.btn-primary`, `.btn-secondary`, `.btn-ghost`
- `.badge-neutral | brand | success | warning | danger | info`, `.dot`
- `.field` for inputs and selects
- `.eyebrow` for small uppercase labels
- Plain `<table>` elements get consistent header, row and hover styles automatically.

## React components (`src/components/ui`)

- `PageHeader`: every page starts with one (eyebrow, title, description, badges, actions)
- `Card`, `StatCard`, `Tabs`, `Badge`, `Segmented`, `HeaderStat(s)`, `EmptyState`

## Navigation

Pages, groups and icons live in `src/config/navigation.js`. The sidebar and the
top-bar breadcrumb both read from it, so a new page only needs an entry there
plus a case in `App.jsx`.
