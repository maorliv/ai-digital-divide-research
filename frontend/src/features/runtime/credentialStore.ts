import { setBearerTokenProvider } from '../../shared/api/index.ts';

// Approved for synthetic V1 only (PA-4, DG-06): the credential lives in the participant tab's
// sessionStorage, never in localStorage or a URL, and the shared API layer sends it as a
// bearer header. If it is lost, the participant enters the code again.
const CREDENTIAL_KEY = 'runtime.credential';

export function storeCredential(credential: string): void {
  sessionStorage.setItem(CREDENTIAL_KEY, credential);
}

export function readCredential(): string | null {
  return sessionStorage.getItem(CREDENTIAL_KEY);
}

export function clearCredential(): void {
  sessionStorage.removeItem(CREDENTIAL_KEY);
}

setBearerTokenProvider(readCredential);
