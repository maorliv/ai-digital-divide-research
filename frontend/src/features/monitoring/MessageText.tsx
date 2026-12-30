import Typography, { type TypographyProps } from '@mui/material/Typography';
import { messageCatalog, timeToken, type CatalogClass } from './messages.he.ts';

/**
 * Renders the catalog entry of one message class and exposes the class for tests (21.5).
 * `time` fills the time placeholder of the classes that state a read time.
 */
export function MessageText({
  messageClass,
  time,
  ...props
}: { messageClass: CatalogClass; time?: string } & Omit<TypographyProps, 'children'>) {
  return (
    <Typography data-message-class={messageClass} {...props}>
      {messageCatalog[messageClass].replace(timeToken, time ?? '')}
    </Typography>
  );
}
