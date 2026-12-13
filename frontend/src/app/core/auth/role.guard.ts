import { inject } from '@angular/core';
import { Router, type CanActivateFn, type UrlTree } from '@angular/router';
import type { Role } from '../models/enums';
import { roleHome } from './role-home';
import { SessionService } from './session.service';

/** Allows only the given roles; any other signed-in role is redirected to its own home. */
export function roleGuard(...allowed: readonly Role[]): CanActivateFn {
  return (): boolean | UrlTree => {
    const router = inject(Router);
    const role = inject(SessionService).role();
    if (role === null) {
      return router.parseUrl('/sign-in');
    }
    return allowed.includes(role) || router.parseUrl(roleHome(role));
  };
}
