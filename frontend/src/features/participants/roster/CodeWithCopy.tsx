import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined';
import Box from '@mui/material/Box';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import { useRef, useState } from 'react';
import { codeCopiedText, copyCodeLabel, copyFallbackText } from '../messages.he.ts';

type CopyOutcome = 'idle' | 'copied' | 'manual';

/**
 * A participant code with a copy button. "Copied" is announced only after the clipboard API
 * resolves. When the API is missing (an insecure address) or rejects, the code text is selected
 * and the researcher is asked to copy it.
 */
export function CodeWithCopy({ code }: { code: string }) {
  const codeRef = useRef<HTMLSpanElement>(null);
  const [outcome, setOutcome] = useState<CopyOutcome>('idle');

  function selectCode() {
    const element = codeRef.current;
    if (!element) return;
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
  }

  async function copy() {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable');
      await navigator.clipboard.writeText(code);
      setOutcome('copied');
    } catch {
      selectCode();
      setOutcome('manual');
    }
  }

  return (
    <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
      <span ref={codeRef}>{code}</span>
      <IconButton size="small" aria-label={`${copyCodeLabel} ${code}`} onClick={() => void copy()}>
        <ContentCopyOutlinedIcon fontSize="small" />
      </IconButton>
      <Typography
        component="span"
        variant="body2"
        role="status"
        sx={{ fontFamily: 'inherit', whiteSpace: 'normal' }}
      >
        {outcome === 'copied' ? codeCopiedText : outcome === 'manual' ? copyFallbackText : ''}
      </Typography>
    </Box>
  );
}
