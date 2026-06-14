# Design

## Color Palette

Light professional palette. Pure white surfaces, blue primary for trust and stability, teal accent for the "evolving" signal.

### OKLCH Tokens

```css
:root {
  /* Surface */
  --bg:        oklch(1.000 0.000 0);       /* pure white */
  --surface:   oklch(0.975 0.002 250);     /* very light cool gray */
  --surface-2: oklch(0.955 0.003 250);     /* slightly deeper for nested panels */

  /* Text */
  --ink:       oklch(0.180 0.015 250);     /* near-black, slight blue cast */
  --muted:     oklch(0.520 0.015 250);     /* secondary text, 4.6:1 vs bg */
  --faint:     oklch(0.680 0.010 250);     /* placeholder, disabled */

  /* Brand */
  --primary:   oklch(0.545 0.180 255);     /* stable blue, trust */
  --primary-hover: oklch(0.480 0.180 255);
  --primary-light: oklch(0.930 0.040 255); /* tinted background for primary elements */

  /* Accent */
  --accent:    oklch(0.620 0.130 150);     /* teal-green, evolution signal */
  --accent-light: oklch(0.940 0.035 150);

  /* Semantic */
  --success:   oklch(0.620 0.170 145);     /* gain / positive */
  --danger:    oklch(0.550 0.200 25);      /* loss / negative */
  --warning:   oklch(0.750 0.150 75);      /* caution */
  --info:      oklch(0.700 0.100 240);     /* neutral info */

  /* Borders */
  --border:    oklch(0.900 0.005 250);
  --border-strong: oklch(0.820 0.008 250);
}
```

### Investment-specific colors

```css
:root {
  --gain:      oklch(0.620 0.170 145);     /* 涨 / 赚 */
  --gain-bg:   oklch(0.950 0.035 145);
  --loss:      oklch(0.550 0.200 25);      /* 跌 / 亏 */
  --loss-bg:   oklch(0.950 0.040 25);
  --hold:      oklch(0.550 0.060 250);     /* 观望 */
  --hold-bg:   oklch(0.940 0.015 250);
}
```

### Color Strategy

**Restrained**: tinted neutrals + primary blue for actions and selection + teal accent sparingly for status and evolution indicators. No more than 10% of any single saturated color on screen at once.

## Typography

One font family: system-ui stack (Inter on macOS/Windows, Noto Sans CJK for Chinese).

```css
:root {
  --font-sans: "Inter", "Noto Sans CJK SC", "PingFang SC", system-ui, -apple-system, sans-serif;
  --font-mono: "JetBrains Mono", "Fira Code", "SF Mono", "Cascadia Code", monospace;
}
```

### Scale (fixed rem, not fluid)

| Token | Size | Weight | Use |
|-------|------|--------|-----|
| --text-xs | 0.75rem (12px) | 400 | captions, labels |
| --text-sm | 0.8125rem (13px) | 400 | secondary body, table cells |
| --text-base | 0.875rem (14px) | 400 | body |
| --text-lg | 1rem (16px) | 600 | section headings |
| --text-xl | 1.25rem (20px) | 600 | page titles |
| --text-2xl | 1.5rem (24px) | 700 | hero metrics |

Ratio: 1.2 between steps. Tight scale for data-dense product UI.

## Spacing

4px base unit.

| Token | Value |
|-------|-------|
| --space-1 | 4px |
| --space-2 | 8px |
| --space-3 | 12px |
| --space-4 | 16px |
| --space-5 | 20px |
| --space-6 | 24px |
| --space-8 | 32px |
| --space-10 | 40px |
| --space-12 | 48px |

## Radius

| Token | Value | Use |
|-------|-------|-----|
| --radius-sm | 4px | buttons, inputs, badges |
| --radius-md | 6px | cards, panels |
| --radius-lg | 8px | modals, large containers |

No pill-shaped buttons. No 16px+ radius. Financial tools look sharper than consumer apps.

## Shadows

Minimal, functional only.

```css
--shadow-sm: 0 1px 2px oklch(0 0 0 / 0.04);
--shadow-md: 0 2px 8px oklch(0 0 0 / 0.06);
--shadow-lg: 0 4px 16px oklch(0 0 0 / 0.08);
```

## Component Patterns

### Metric Card
Small, dense. Number dominant, label secondary. No decorative icons inside.

### Data Table
Alternating row tint (surface vs bg). Compact rows (32-36px). Right-aligned numbers. Monospace for stock codes and prices.

### Status Badges
Filled pill with white text for BUY (green), SELL (red), HOLD (gray). Small, inline.

### Agent Pipeline Visualization
Horizontal flow diagram. Each agent as a labeled node. Active agent pulses. Completed agents show checkmark.

### Vote Display
4 expert cards in a row. Each shows vote emoji + name + reasoning. Final decision below with visual emphasis.

## Motion

- 150-200ms ease-out for state transitions
- No decorative animations
- Agent pipeline: active node pulses with opacity 0.6-1.0
- Numbers: count-up animation on data load (subtle, 300ms)
- Reduced motion: all transitions become instant
