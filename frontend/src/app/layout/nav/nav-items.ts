import type { Role } from '../../core/models/enums';

export interface NavItem {
  readonly path: string;
  readonly label: string;
}

/** Navigation entries per role; the first entry of each role is its home (see role-home.ts). */
export const NAV_ITEMS: Readonly<Record<Role, readonly NavItem[]>> = {
  APPLICANT: [
    { path: '/apply', label: 'Apply' },
    { path: '/track', label: 'Track' },
    { path: '/repay', label: 'Repay' },
  ],
  POLICY_MANAGER: [{ path: '/policy', label: 'Policy Editor' }],
  UNDERWRITER: [{ path: '/workbench', label: 'Workbench' }],
  OPERATIONS: [
    { path: '/operations', label: 'Repayments & EOD' },
    { path: '/operations/disbursements', label: 'Disbursements' },
  ],
  ADMIN: [{ path: '/admin', label: 'Admin Dashboard' }],
};

export function navItemsFor(role: Role): readonly NavItem[] {
  return NAV_ITEMS[role];
}
