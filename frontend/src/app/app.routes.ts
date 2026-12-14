import type { CanActivateFn, Route, Routes } from '@angular/router';
import { authGuard, homeRedirectGuard } from './core/auth/auth.guard';
import { roleGuard } from './core/auth/role.guard';
import type { Role } from './core/models/enums';
import { AdminTabsComponent } from './features/admin/admin-tabs.component';

/** Every feature route is behind sign-in and behind exactly one role. */
function guardedFor(role: Role): CanActivateFn[] {
  return [authGuard, roleGuard(role)];
}

const applicantRoutes: Routes = [
  {
    path: 'apply',
    canActivate: guardedFor('APPLICANT'),
    loadChildren: () => import('./features/applicant/apply/apply.routes').then((m) => m.routes),
  },
  {
    path: 'track',
    canActivate: guardedFor('APPLICANT'),
    loadChildren: () => import('./features/applicant/track/track.routes').then((m) => m.routes),
  },
  {
    path: 'repay',
    canActivate: guardedFor('APPLICANT'),
    loadChildren: () => import('./features/applicant/repay/repay.routes').then((m) => m.routes),
  },
];

const staffRoutes: Routes = [
  {
    path: 'policy',
    canActivate: guardedFor('POLICY_MANAGER'),
    loadChildren: () => import('./features/policy-editor/policy.routes').then((m) => m.routes),
  },
  {
    path: 'workbench',
    canActivate: guardedFor('UNDERWRITER'),
    loadChildren: () => import('./features/workbench/workbench.routes').then((m) => m.routes),
  },
  {
    path: 'operations',
    canActivate: guardedFor('OPERATIONS'),
    children: [
      {
        path: 'disbursements',
        loadChildren: () =>
          import('./features/operations/disbursements.routes').then((m) => m.routes),
      },
      {
        path: '',
        pathMatch: 'full',
        loadChildren: () =>
          import('./features/operations/operations-home.routes').then((m) => m.routes),
      },
    ],
  },
  {
    path: 'admin',
    canActivate: guardedFor('ADMIN'),
    component: AdminTabsComponent,
    children: [
      {
        path: 'portfolio',
        loadChildren: () => import('./features/admin/portfolio.routes').then((m) => m.routes),
      },
      {
        path: 'audit-log',
        loadChildren: () => import('./features/admin/audit-log.routes').then((m) => m.routes),
      },
      {
        path: '',
        pathMatch: 'full',
        loadChildren: () => import('./features/admin/applications.routes').then((m) => m.routes),
      },
    ],
  },
];

const signInRoute: Route = {
  path: 'sign-in',
  loadComponent: () => import('./features/sign-in/sign-in.page').then((m) => m.SignInPage),
};

/** '' and unknown URLs go to the role home (or /sign-in); see homeRedirectGuard. */
const fallbackRoutes: Routes = [
  { path: '', pathMatch: 'full', canActivate: [homeRedirectGuard], children: [] },
  { path: '**', canActivate: [homeRedirectGuard], children: [] },
];

export const routes: Routes = [signInRoute, ...applicantRoutes, ...staffRoutes, ...fallbackRoutes];
