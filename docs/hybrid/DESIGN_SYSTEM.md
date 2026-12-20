# Dark Editorial — design system for AI Writing Office

One system for every page. Tokens live in `web/vercel-office/public/studio-shell.css` (`:root`) and the neutral ramp in `editorial-palette.css`. Standalone pages (Start, Intelligence, Graphify) repeat the same values in their own file because they do not load the shell.

## Colour

| Role | Value | Use |
| --- | --- | --- |
| Page | `#10182A` to `#121B2E` tone step | Body only |
| Card | `--surface-card` | Panels and sections |
| Raised | `--surface-raised` | The one hero surface of a view, menus, dialogs |
| Hairline | `--studio-hairline` / `--studio-hairline-strong` | Borders and dividers |
| Ink | `--studio-ink` `#f0f4fc`, muted `--studio-muted` `#bfcee2` | Text |
| Identity | `--studio-accent` `#f1a9ce`, soft `--studio-accent-soft` `#ffd0e4`, deep `--studio-accent-deep` `#e58fb8` | Current page, selected item, small marks |
| Primary action | `--studio-primary` `#ffffff` on `--studio-primary-ink` `#141b28` | The single main action of a view |
| Success / warning / danger | `#a6ece1` / `#f2c879` / `#ffb4b4` | Status only, always with a text label |
| Focus | `--studio-focus` `#8ce5df` | Focus ring, 2px, offset 2–4px |

Powder pink is identity, not decoration: it says where you are and what is selected. It is never a status colour and never a large fill. Surfaces stay neutral; gradients are tone steps inside the navy, never hue to hue. No coloured glow, no blur behind static cards.

The former coral accent family was mapped tone for tone onto the powder-pink ramp (same lightness and alpha, hue 329°). Dark reds, danger tones, paper whites, brand logos and the 3D stage backdrop were not changed. The CSS variable `--accent-coral` / `--ec-coral` keeps its old name for compatibility and now holds the deep pink step.

## Type

Editorial Studio Sans 400 and 600. Newsreader 500 only for the Start headline. Sizes: 12, 13, 14, 16, 20, 24, 32; display above that only on Start and the dashboard hero. Nothing under 12px except global navigation labels (11px). Letter-spacing 0; `-0.02em` only from 40px. Sentence case. No kicker or eyebrow above a heading, no uppercase tracked labels.

## Shape and space

Spacing 4, 8, 12, 16, 24, 32, 48. Radius: 8 controls, 12 buttons and inputs, 16 cards, 24 the dashboard hero only. Pills only for status chips. One border weight (1px hairline). A card never sits inside a card: the inner one becomes a plain row with a hairline divider.

## Controls

- Primary: white fill, one per view. Secondary: transparent with `--studio-hairline-strong`. Destructive: danger outline, never filled.
- Minimum target 44px on touch, 40px on desktop.
- Disabled: 45% opacity and `not-allowed`; never looks like a different colour of button.
- Press: `scale(.98)`; hover changes colour only.

## States

- Empty: one sentence saying what will appear, one action.
- Loading: text or skeleton in place; no spinner loops left running.
- Error: what happened and what to do next, in the user's language. Never a raw exception.
- Infrastructure and agent status show only what was verified. A configured resource is not shown as ready, available or healthy without evidence; unknown is shown as unknown.

## Motion

160–220ms, ease-out, transform and opacity only. Strong motion belongs to Start, EVA and WebGL. Everything honours `prefers-reduced-motion`.

## Rules for changes

No new stylesheet systems and no new override layers. Edit the file that owns the rule. Shared files (`studio-shell.css`, `studio-editorial.css`, `studio-icons.css`, `editorial-palette.css`, `office-navigation.*`) change only through the integration owner. The global navigation keeps its structure and behaviour; only its identity colour follows this system. Run `python scripts/update_asset_manifest.py` after any public file changes.
