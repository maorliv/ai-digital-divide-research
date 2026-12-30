import { useEffect, type RefObject } from 'react';

/**
 * A freeze removes the save buttons. If one of them had the focus, the browser drops it to the
 * page body, so move it to the form instead. Focus on any other control is left alone.
 */
export function useFocusOnFreeze(readOnly: boolean, form: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    if (readOnly && document.activeElement === document.body) {
      form.current?.focus();
    }
  }, [readOnly, form]);
}
