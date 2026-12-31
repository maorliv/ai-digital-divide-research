import Box from '@mui/material/Box';

/**
 * Stored text shown exactly as it is: one React text node, so markup is never interpreted, with
 * whitespace and line breaks kept. Long text scrolls inside a focusable, named region.
 */
export function PlainText({ text, label }: { text: string; label: string }) {
  return (
    <Box
      role="region"
      tabIndex={0}
      aria-label={label}
      dir="auto"
      data-plain-text
      sx={{
        whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere',
        unicodeBidi: 'plaintext',
        maxHeight: 320,
        overflow: 'auto',
        p: 2,
        border: 1,
        borderColor: 'divider',
        borderRadius: 1,
        bgcolor: 'background.paper',
      }}
    >
      {text}
    </Box>
  );
}
