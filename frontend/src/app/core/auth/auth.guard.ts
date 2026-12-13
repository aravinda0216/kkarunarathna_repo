import { inject } from '@angular/core';
import { Router, type CanActivateFn, type UrlTree } from '@angular/router';
import { roleHome } from './role-home';
import { SessionService } from './session.service';

const SIGN_IN_URL = '/sign-in';

/** Lets signed-in users through; everyone else is sent to /sign-in. */
export const authGuard: CanActivateFn = (): boolean | UrlTree => {
  const router = inject(Router);
  return inject(SessionService).isAuthenticated() || router.parseUrl(SIGN_IN_URL);
};

/** Target of '' and unknown URLs: the signed-in role's home, or /sign-in when there is none. */
export const homeRedirectGuard: CanActivateFn = (): UrlTree => {
  const router = inject(Router);
  const role = inject(SessionService).role();
  return router.parseUrl(role === null ? SIGN_IN_URL : roleHome(role));
};
