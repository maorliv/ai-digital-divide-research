/** The server limit on message length (design, "Validation", 5.2). */
export const MAX_CONTENT_LENGTH = 10_000;

// The characters for which Python's `str.isspace()` is true, so the blank rule here matches the
// server's `str.strip()` check exactly. JavaScript's `trim()` uses a slightly different set.
const PYTHON_WHITESPACE = new Set<number>([
  0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x85, 0xa0, 0x1680, 0x2000, 0x2001,
  0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f,
  0x205f, 0x3000,
]);

export type ContentProblem = 'blank_content' | 'too_long';

/** Applies the server's two content rules before a message is sent (design, "Validation"). */
export function checkContent(content: string): ContentProblem | null {
  const codePoints = [...content];
  if (codePoints.every((char) => PYTHON_WHITESPACE.has(char.codePointAt(0) as number))) {
    return 'blank_content';
  }
  // Pydantic counts code points, not UTF-16 code units.
  if (codePoints.length > MAX_CONTENT_LENGTH) {
    return 'too_long';
  }
  return null;
}
