import Alert from '@mui/material/Alert';
import Typography from '@mui/material/Typography';
import { describeIssue, type ReasonIssue } from '../../shared/messages/reasonMessages.he.ts';

interface PathValidationReportProps {
  issues: ReasonIssue[];
  /** True while the form differs from the last saved path. */
  unsaved: boolean;
}

/**
 * Summary of every issue of the last save. The server decides validity: this panel only shows
 * what it returned, with the Hebrew text per reason code and the activity position.
 */
export function PathValidationReport({ issues, unsaved }: PathValidationReportProps) {
  return (
    <section aria-label="דוח תקינות המסלול">
      {unsaved && (
        <Typography variant="body2" role="status">
          יש שינויים שלא נשמרו. הדוח מציג את השמירה האחרונה.
        </Typography>
      )}
      {issues.length > 0 && (
        <Alert severity="warning">
          <Typography variant="body1" component="p">
            המסלול אינו ניתן לשיבוץ מהסיבות הבאות:
          </Typography>
          <ul>
            {issues.map((issue, index) => (
              <li key={`${issue.code}:${String(issue.position ?? '')}:${String(index)}`}>
                {describeIssue(issue)}
              </li>
            ))}
          </ul>
        </Alert>
      )}
    </section>
  );
}
