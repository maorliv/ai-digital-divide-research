---
inclusion: always
---

# UI/UX Guidelines

Authoritative source for visual identity and UI styling. Goal: a recognizable shared visual identity across independently built features, not identical page layouts. Hebrew RTL and MUI selection are defined in `product.md` and `tech.md`; theme file locations in `structure.md`.

## Visual identity

- Academic, professional, minimalist. Light mode only in V1. Minimal shadows and decorative elements.
- Colors: primary `#1E3A5F`, accent `#2563EB`, page background `#F5F7FA`, surface `#FFFFFF`.
- Font: Heebo, bundled locally via `@fontsource/heebo`. No external font CDN at runtime.
- Default border radius 8px. Spacing in multiples of 8px.

## Typography

Use rem units. These are project defaults, not statutory minimum font sizes.

- Page heading 28px (1.75rem); secondary heading 22px (1.375rem); section heading 18px (1.125rem)
- Body text 16px; buttons and input fields 16px; secondary text 14px (0.875rem)
- Participant task instructions 18px (1.125rem)
- Default body line height 1.5

## Accessibility

Reference Israeli Standard SI 5568 Part 1; the engineering target is WCAG 2.2 AA ([WCAG 2.2](https://www.w3.org/TR/WCAG22/)). Do not claim accessibility compliance without verification.

- Normal text contrast at least 4.5:1; large text (as defined by WCAG) at least 3:1
- Essential non-text UI indicators at least 3:1 against adjacent colors, where applicable
- Support text enlargement to 200% without loss of content or functionality
- Do not communicate meaning through color alone
- Support keyboard navigation with visible focus indicators
- Prefer dark semantic color variants for text on light backgrounds; verify actual contrast ratios
- Directional icons must respect RTL direction; do not mirror non-directional icons

## Component consistency

- Primary actions: contained buttons. Secondary actions: outlined buttons by default. Destructive actions: error color.
- Input fields: MUI outlined variant by default.
- Semantic colors: green success, red error, orange warning, blue information, subject to the accessibility rules above.
- Use MUI Icons exclusively in V1.
- Reuse suitable existing shared components before creating alternatives.

## Design freedom

Developers retain discretion over navigation, page layouts, content arrangement, component selection, and interaction design. Do not prescribe fixed researcher or participant page layouts. Research-related visual consistency and experimental bias requirements are in `research-guardrails.md`.

## Implementation

- Visual defaults will be implemented through a centralized MUI theme during shared infrastructure setup, before parallel frontend implementation. The theme is planned and does not yet exist.
- Reuse theme tokens rather than hardcoding equivalent styles in individual features.
