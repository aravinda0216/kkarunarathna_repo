import type { HttpInterceptorFn } from '@angular/common/http';
import { authInterceptor } from './auth.interceptor';
import { correlationIdInterceptor } from './correlation-id.interceptor';
import { errorInterceptor } from './error.interceptor';

/**
 * Registered order. The error interceptor sits outside auth so the 401 redirect sees the raw
 * HttpErrorResponse before it is converted into an ApiError.
 */
export const APP_INTERCEPTORS: HttpInterceptorFn[] = [
  correlationIdInterceptor,
  errorInterceptor,
  authInterceptor,
];
