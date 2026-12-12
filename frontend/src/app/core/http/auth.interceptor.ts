import { HttpErrorResponse, type HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import { SessionService } from '../auth/session.service';

const API_PREFIX = `${environment.apiBaseUrl}/api/v1`;
const SIGN_IN_PATH = `${API_PREFIX}/auth/sign-in`;

/** Sends the bearer token on API calls and redirects to /sign-in when the API returns 401. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith(API_PREFIX)) {
    return next(req);
  }
  const session = inject(SessionService);
  const router = inject(Router);
  const token = session.token();
  const outgoing = token === null ? req : req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  return next(outgoing).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse && error.status === 401 && req.url !== SIGN_IN_PATH) {
        session.clear();
        void router.navigateByUrl('/sign-in');
      }
      return throwError(() => error);
    }),
  );
};
