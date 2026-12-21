import { expect, type APIRequestContext, type Page } from '@playwright/test';

export type Role = 'APPLICANT' | 'POLICY_MANAGER' | 'UNDERWRITER' | 'OPERATIONS' | 'ADMIN';

export interface SeededIdentity {
  readonly userId: string;
  readonly displayName: string;
  readonly role: Role;
  readonly home: string;
  readonly roleLabel: string;
}

/** Seeded users (backend/seed/users.json) keyed by a short alias; applicants have two. */
export const SEEDED_IDENTITIES = {
  applicant: { userId: 'u-applicant-1', displayName: 'Asha Verma', role: 'APPLICANT', home: '/apply', roleLabel: 'Applicant' },
  secondApplicant: { userId: 'u-applicant-2', displayName: 'Rohan Mehta', role: 'APPLICANT', home: '/apply', roleLabel: 'Applicant' },
  policyManager: { userId: 'u-policy-manager', displayName: 'Priya Nair', role: 'POLICY_MANAGER', home: '/policy', roleLabel: 'Policy manager' },
  underwriter: { userId: 'u-underwriter', displayName: 'Vikram Rao', role: 'UNDERWRITER', home: '/workbench', roleLabel: 'Underwriter' },
  operations: { userId: 'u-operations', displayName: 'Meera Iyer', role: 'OPERATIONS', home: '/operations', roleLabel: 'Operations' },
  admin: { userId: 'u-admin', displayName: 'Arjun Kapoor', role: 'ADMIN', home: '/admin', roleLabel: 'Administrator' },
} as const satisfies Record<string, SeededIdentity>;

export type IdentityKey = keyof typeof SEEDED_IDENTITIES;

/** Signs in through the /sign-in screen and waits until the role home is shown. */
export async function signInAs(page: Page, key: IdentityKey): Promise<SeededIdentity> {
  const identity: SeededIdentity = SEEDED_IDENTITIES[key];
  await page.goto('/sign-in');
  await page.getByRole('radio', { name: new RegExp(identity.displayName) }).check();
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(identity.home);
  return identity;
}

/**
 * Runs `use` with API headers for `key`'s own session (through the SPA's /api proxy, so only
 * E2E_BASE_URL matters), then signs that session out so no tokens are left behind.
 */
export async function withApiSession<T>(
  request: APIRequestContext,
  key: IdentityKey,
  use: (headers: Record<string, string>) => Promise<T>,
): Promise<T> {
  const signIn = await request.post('/api/v1/auth/sign-in', {
    data: { user_id: SEEDED_IDENTITIES[key].userId },
  });
  expect(signIn.ok()).toBe(true);
  const { token } = (await signIn.json()) as { token: string };
  const headers = { Authorization: `Bearer ${token}` };
  try {
    return await use(headers);
  } finally {
    // Cleanup never throws: a failure here must not mask the error raised by `use`.
    const status = await request
      .post('/api/v1/auth/sign-out', { headers })
      .then((response) => response.status())
      .catch(() => 0);
    expect.soft(status, 'API session sign-out').toBe(204);
  }
}
