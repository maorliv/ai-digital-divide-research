/** A top-level card of a tab: a task, a path or a creation form. */
export const cardSx = { p: { xs: 2, sm: 3 } } as const;

/** A part inside a card: tinted and flat, so cards are not stacked on cards. */
export const nestedSurfaceSx = {
  p: { xs: 2, sm: 3 },
  bgcolor: 'background.default',
  boxShadow: 'none',
} as const;
