import { expect, type Page } from '@playwright/test';

export type Role = 'APPLICANT' | 'POLICY_MANAGER' | 'UNDERWRITER' | 'OPERATIONS' | 'ADMIN';

export interface SeededIdentity {
  readonly displayName: string;
  readonly role: Role;
  readonly home: string;
  readonly roleLabel: string;
}

/** Seeded users (backend/seed/users.json) keyed by a short alias; applicants have two. */
export const SEEDED_IDENTITIES = {
  applicant: { displayName: 'Asha Verma', role: 'APPLICANT', home: '/apply', roleLabel: 'Applicant' },
  secondApplicant: { displayName: 'Rohan Mehta', role: 'APPLICANT', home: '/apply', roleLabel: 'Applicant' },
  policyManager: { displayName: 'Priya Nair', role: 'POLICY_MANAGER', home: '/policy', roleLabel: 'Policy manager' },
  underwriter: { displayName: 'Vikram Rao', role: 'UNDERWRITER', home: '/workbench', roleLabel: 'Underwriter' },
  operations: { displayName: 'Meera Iyer', role: 'OPERATIONS', home: '/operations', roleLabel: 'Operations' },
  admin: { displayName: 'Arjun Kapoor', role: 'ADMIN', home: '/admin', roleLabel: 'Administrator' },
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
