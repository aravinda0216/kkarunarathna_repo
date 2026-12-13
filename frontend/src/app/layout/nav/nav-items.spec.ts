import { ROLE_HOME } from '../../core/auth/role-home';
import type { Role } from '../../core/models/enums';
import { NAV_ITEMS, navItemsFor } from './nav-items';

const ROLES = Object.keys(ROLE_HOME) as Role[];

describe('navItemsFor', () => {
  it.each(ROLES)('lists the role home first for %s', (role) => {
    expect(navItemsFor(role)[0]?.path).toBe(ROLE_HOME[role]);
  });

  it('shows applicants Apply, Track and Repay only', () => {
    expect(navItemsFor('APPLICANT').map((item) => item.label)).toEqual(['Apply', 'Track', 'Repay']);
  });

  it('shows operations its two screens', () => {
    expect(navItemsFor('OPERATIONS').map((item) => item.path)).toEqual([
      '/operations',
      '/operations/disbursements',
    ]);
  });

  it('never shares a destination between roles', () => {
    const paths = ROLES.flatMap((role) => NAV_ITEMS[role].map((item) => item.path));
    expect(new Set(paths).size).toBe(paths.length);
  });
});
