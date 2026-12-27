import Alert from '@mui/material/Alert';
import Typography from '@mui/material/Typography';
import { describeIssue } from '../../../shared/messages/reasonMessages.he.ts';
import type { AssignmentPreview } from '../api/participantsApi.ts';
import {
  freezeWarningBody,
  freezeWarningIssuesHeading,
  freezeWarningNoIssues,
  freezeWarningTitle,
  selectedPathText,
} from '../messages.he.ts';

/** Built from the preview response alone. It lists every path that is not assignable. */
export function FreezeWarning({
  preview,
  selectedPathName,
}: {
  preview: AssignmentPreview;
  selectedPathName: string;
}) {
  const blocked = preview.paths.filter((path) => !path.assignable);
  return (
    <Alert severity="warning" icon={false} role="alert">
      <Typography component="h3" variant="h6" gutterBottom>
        {freezeWarningTitle}
      </Typography>
      <Typography gutterBottom>{freezeWarningBody}</Typography>
      <Typography gutterBottom>{selectedPathText(selectedPathName)}</Typography>
      {blocked.length === 0 ? (
        <Typography>{freezeWarningNoIssues}</Typography>
      ) : (
        <>
          <Typography>{freezeWarningIssuesHeading}</Typography>
          <ul>
            {blocked.map((path) => (
              <li key={path.path_id}>
                {path.path_name}
                <ul>
                  {path.issues.map((issue, index) => (
                    <li key={`${issue.code}-${issue.activity_id ?? index}`}>
                      {describeIssue(issue)}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </>
      )}
    </Alert>
  );
}
