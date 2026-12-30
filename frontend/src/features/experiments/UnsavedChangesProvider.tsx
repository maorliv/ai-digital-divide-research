import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogContentText from '@mui/material/DialogContentText';
import DialogTitle from '@mui/material/DialogTitle';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useBlocker } from 'react-router';
import { UnsavedChangesContext } from './useUnsavedChangesGuard.ts';

/**
 * Asks before leaving while any registered form has unsaved changes: a router blocker for
 * in-app navigation and `beforeunload` for reload or close. A change of search params or hash
 * on the same path never blocks, so the participants tab keeps working.
 */
export function UnsavedChangesProvider({ children }: { children: ReactNode }) {
  const dirtyIds = useRef(new Set<string>());
  const [dirtyCount, setDirtyCount] = useState(0);

  const register = useCallback((id: string, dirty: boolean) => {
    const ids = dirtyIds.current;
    if (dirty === ids.has(id)) {
      return;
    }
    if (dirty) {
      ids.add(id);
    } else {
      ids.delete(id);
    }
    setDirtyCount(ids.size);
  }, []);
  const registry = useMemo(() => ({ register }), [register]);

  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      dirtyIds.current.size > 0 && currentLocation.pathname !== nextLocation.pathname,
  );

  useEffect(() => {
    if (dirtyCount === 0) {
      return;
    }
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener('beforeunload', warn);
    return () => {
      window.removeEventListener('beforeunload', warn);
    };
  }, [dirtyCount]);

  return (
    <UnsavedChangesContext.Provider value={registry}>
      {children}
      <Dialog
        open={blocker.state === 'blocked'}
        onClose={() => {
          blocker.reset?.();
        }}
        aria-labelledby="unsaved-changes-title"
        aria-describedby="unsaved-changes-text"
      >
        <DialogTitle id="unsaved-changes-title">יש שינויים שלא נשמרו</DialogTitle>
        <DialogContent>
          <DialogContentText id="unsaved-changes-text">
            אם תעזבו את הדף, השינויים שהוזנו יאבדו.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button
            variant="outlined"
            autoFocus
            onClick={() => {
              blocker.reset?.();
            }}
          >
            הישארות בדף
          </Button>
          <Button
            variant="outlined"
            color="error"
            onClick={() => {
              blocker.proceed?.();
            }}
          >
            יציאה ללא שמירה
          </Button>
        </DialogActions>
      </Dialog>
    </UnsavedChangesContext.Provider>
  );
}
