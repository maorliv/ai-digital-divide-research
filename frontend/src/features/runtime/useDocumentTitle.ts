import { useEffect } from 'react';

/**
 * Names the browser tab after the visible page heading, so each participant stage has its own
 * title. Only existing heading text is used, the same in every condition.
 */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title;
  }, [title]);
}
