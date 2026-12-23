import Typography from '@mui/material/Typography';

/** Plain-text research content: line breaks kept, direction per text, never interpreted as markup. */
export function PlainText({ value }: { value: string }) {
  return (
    <Typography component="div" dir="auto" sx={{ whiteSpace: 'pre-wrap' }}>
      {value}
    </Typography>
  );
}
