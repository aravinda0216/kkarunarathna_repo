import type { Role } from '../models/enums';
import { ROLE_HOME, roleHome } from './role-home';

const EXPECTED_HOMES: readonly (readonly [Role, string])[] = [
  ['APPLICANT', '/apply'],
  ['POLICY_MANAGER', '/policy'],
  ['UNDERWRITER', '/workbench'],
  ['OPERATIONS', '/operations'],
  ['ADMIN', '/admin'],
];

describe('roleHome', () => {
  it.each(EXPECTED_HOMES)('maps %s to %s', (role, home) => {
    expect(roleHome(role)).toBe(home);
  });

  it('covers every role exactly once', () => {
    expect(Object.keys(ROLE_HOME).sort()).toEqual(EXPECTED_HOMES.map(([role]) => role).sort());
  });
});
