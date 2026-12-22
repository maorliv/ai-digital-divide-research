type BearerTokenProvider = () => string | null;

let bearerTokenProvider: BearerTokenProvider | null = null;

/**
 * The feature that owns the credential (Runtime, for the participant) registers where to
 * read it from. Every request then carries it as a bearer header, so components that make
 * requests never receive the credential themselves. Pass null to stop sending it.
 */
export function setBearerTokenProvider(provider: BearerTokenProvider | null): void {
  bearerTokenProvider = provider;
}

export function currentBearerToken(): string | null {
  return bearerTokenProvider ? bearerTokenProvider() : null;
}
