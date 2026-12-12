import {
  HttpClient,
  type HttpHandlerFn,
  HttpRequest,
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { throwError } from 'rxjs';
import { ApiError, customerMessages, fieldErrors, reasonCodes } from './api-error';
import { errorInterceptor } from './error.interceptor';

describe('errorInterceptor and ApiError', () => {
  let http: HttpClient;
  let controller: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    controller = TestBed.inject(HttpTestingController);
  });

  function fail(status: number, body: object | string | null, headers: Record<string, string> = {}): ApiError {
    let captured: unknown;
    http.get('/api/v1/x').subscribe({ error: (e: unknown) => (captured = e) });
    controller.expectOne('/api/v1/x').flush(body, { status, statusText: 'err', headers });
    expect(captured).toBeInstanceOf(ApiError);
    return captured as ApiError;
  }

  it('maps the error envelope', () => {
    const error = fail(
      422,
      {
        code: 'POLICY_VIOLATION',
        message: 'Application violates product policy',
        details: {
          reason_codes: ['R-INC-01', 7],
          customer_messages: ['Income too low', 3],
        },
      },
      { 'X-Correlation-ID': 'cid-1' },
    );
    expect(error.status).toBe(422);
    expect(error.code).toBe('POLICY_VIOLATION');
    expect(error.message).toBe('Application violates product policy');
    expect(error.correlationId).toBe('cid-1');
    expect(error.name).toBe('ApiError');
    expect(reasonCodes(error)).toEqual(['R-INC-01']);
    expect(customerMessages(error)).toEqual(['Income too low']);
  });

  it('exposes field errors', () => {
    const error = fail(422, {
      code: 'VALIDATION_ERROR',
      message: 'Invalid',
      details: { errors: [{ field: 'amount', message: 'Bad' }, { field: 1 }, 'x'] },
    });
    expect(fieldErrors(error)).toEqual([{ field: 'amount', message: 'Bad' }]);
  });

  it('returns empty helpers when details are absent', () => {
    const error = fail(409, { code: 'INVALID_STATE', message: 'Nope', details: 'oops' });
    expect(error.details).toEqual({});
    expect(fieldErrors(error)).toEqual([]);
    expect(reasonCodes(error)).toEqual([]);
    expect(customerMessages(error)).toEqual([]);
  });

  it('falls back to a generic error for non-envelope bodies', () => {
    const error = fail(500, '<html>boom</html>');
    expect(error.code).toBe('INTERNAL_ERROR');
    expect(error.message).toContain('Something went wrong');
    expect(error.correlationId).toBeNull();
    expect(fail(500, [1]).code).toBe('INTERNAL_ERROR');
    expect(fail(500, null).code).toBe('INTERNAL_ERROR');
  });

  it('reports network failures', () => {
    let captured: unknown;
    http.get('/api/v1/x').subscribe({ error: (e: unknown) => (captured = e) });
    controller.expectOne('/api/v1/x').error(new ProgressEvent('error'));
    expect(captured).toMatchObject({ status: 0, code: 'NETWORK_ERROR' });
  });

  it('passes through non-HTTP errors', () => {
    const boom = new Error('boom');
    let captured: unknown;
    const next: HttpHandlerFn = () => throwError(() => boom);
    errorInterceptor(new HttpRequest('GET', '/x'), next).subscribe({
      error: (e: unknown) => (captured = e),
    });
    expect(captured).toBe(boom);
  });
});
