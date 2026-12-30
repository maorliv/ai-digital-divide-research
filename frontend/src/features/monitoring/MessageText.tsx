import Typography, { type TypographyProps } from '@mui/material/Typography';
import { messageCatalog, type CatalogClass } from './messages.he.ts';

/** Renders the catalog entry of one message class and exposes the class for tests (21.5). */
export function MessageText({
  messageClass,
  ...props
}: { messageClass: CatalogClass } & Omit<TypographyProps, 'children'>) {
  return (
    <Typography data-message-class={messageClass} {...props}>
      {messageCatalog[messageClass]}
    </Typography>
  );
}
