import { TestBed } from '@angular/core/testing';
import { Router, provideRouter, type Route } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../../app.routes';
import type { UserView } from '../models/auth.models';
import type { Role } from '../models/enums';
import { roleGuard } from './role.guard';
import { ROLE_HOME } from './role-home';
import { SessionService } from './session.service';

const USERS: readonly UserView[] = [
  { id: 'u-applicant-1', display_name: 'Asha Verma', role: 'APPLICANT' },
  { id: 'u-policy-manager', display_name: 'Priya Nair', role: 'POLICY_MANAGER' },
  { id: 'u-underwriter', display_name: 'Vikram Rao', role: 'UNDERWRITER' },
  { id: 'u-operations', display_name: 'Meera Iyer', role: 'OPERATIONS' },
  { id: 'u-admin', display_name: 'Arjun Kapoor', role: 'ADMIN' },
];

/** Every guarded URL in the app and the only role allowed to open it. */
const GUARDED_URLS: readonly (readonly [string, Role])[] = [
  ['/apply', 'APPLICANT'],
  ['/track', 'APPLICANT'],
  ['/repay', 'APPLICANT'],
  ['/policy', 'POLICY_MANAGER'],
  ['/workbench', 'UNDERWRITER'],
  ['/operations', 'OPERATIONS'],
  ['/operations/disbursements', 'OPERATIONS'],
  ['/admin', 'ADMIN'],
  ['/admin/portfolio', 'ADMIN'],
  ['/admin/audit-log', 'ADMIN'],
];

const PUBLIC_PATHS = new Set(['sign-in', '', '**']);

const CASES = USERS.flatMap((user) =>
  GUARDED_URLS.map(([url, owner]) => [user.display_name, url, owner, user] as const),
);

describe('roleGuard on a single route', () => {
  it('redirects to /sign-in when the session has no role', async () => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'sign-in', children: [] },
          { path: 'admin-only', canActivate: [roleGuard('ADMIN')], children: [] },
        ]),
      ],
    });
    TestBed.inject(SessionService).setSession('tok');
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/admin-only');
    expect(TestBed.inject(Router).url).toBe('/sign-in');
  });
});

describe('role guards across the real route table', () => {
  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({ providers: [provideRouter(routes)] });
  });

  it('enumerates every guarded top-level route of the app', () => {
    const guardedPaths = routes
      .filter((route: Route) => !PUBLIC_PATHS.has(route.path ?? ''))
      .map((route) => route.path);
    const covered = new Set(GUARDED_URLS.map(([url]) => url.split('/')[1]));
    expect(guardedPaths.every((path) => covered.has(path ?? ''))).toBe(true);
  });

  it.each(CASES)('%s opening %s (owner %s) ends on the right page', async (_name, url, owner, user) => {
    TestBed.inject(SessionService).setSession('tok', user);
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url);
    const expected = user.role === owner ? url : ROLE_HOME[user.role];
    expect(TestBed.inject(Router).url).toBe(expected);
  });

  it.each(GUARDED_URLS)('sends an anonymous visitor from %s to /sign-in', async (url) => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url);
    expect(TestBed.inject(Router).url).toBe('/sign-in');
  });
});
