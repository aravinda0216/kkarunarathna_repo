import type { Role } from '../models/enums';

/** The single place that maps a role to the route it lands on after sign-in. */
export const ROLE_HOME: Readonly<Record<Role, string>> = {
  APPLICANT: '/apply',
  POLICY_MANAGER: '/policy',
  UNDERWRITER: '/workbench',
  OPERATIONS: '/operations',
  ADMIN: '/admin',
};

export function roleHome(role: Role): string {
  return ROLE_HOME[role];
}
