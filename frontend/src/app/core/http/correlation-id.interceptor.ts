import type { HttpInterceptorFn } from '@angular/common/http';

/** Adds a fresh X-Correlation-ID to every request that does not already carry one. */
export const correlationIdInterceptor: HttpInterceptorFn = (req, next) => {
  if (req.headers.has('X-Correlation-ID')) {
    return next(req);
  }
  return next(req.clone({ setHeaders: { 'X-Correlation-ID': crypto.randomUUID() } }));
};
