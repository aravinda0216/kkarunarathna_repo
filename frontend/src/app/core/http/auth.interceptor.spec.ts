import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SessionService } from '../auth/session.service';
import { APP_INTERCEPTORS } from './interceptors';

describe('authInterceptor', () => {
  let http: HttpClient;
  let controller: HttpTestingController;
  let session: SessionService;
  let navigate: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors(APP_INTERCEPTORS)),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    controller = TestBed.inject(HttpTestingController);
    session = TestBed.inject(SessionService);
    navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  });

  afterEach(() => {
    controller.verify();
  });

  it('sends the stored bearer token', () => {
    session.setSession('tok-1');
    http.get('/api/v1/auth/me').subscribe();
    const req = controller.expectOne('/api/v1/auth/me');
    expect(req.request.headers.get('Authorization')).toBe('Bearer tok-1');
    req.flush({});
  });

  it('sends no Authorization header without a token', () => {
    http.get('/api/v1/auth/me').subscribe();
    const req = controller.expectOne('/api/v1/auth/me');
    expect(req.request.headers.has('Authorization')).toBe(false);
    req.flush({});
  });

  it('does not attach the token to non-API requests', () => {
    session.setSession('tok-1');
    http.get('/assets/x.json').subscribe();
    const req = controller.expectOne('/assets/x.json');
    expect(req.request.headers.has('Authorization')).toBe(false);
    req.flush({});
  });

  it('clears the session and redirects to /sign-in on 401', () => {
    session.setSession('tok-1');
    let failure: unknown;
    http.get('/api/v1/loans').subscribe({ error: (e: unknown) => (failure = e) });
    controller
      .expectOne('/api/v1/loans')
      .flush(
        { code: 'UNAUTHENTICATED', message: 'Sign in required', details: {} },
        { status: 401, statusText: 'Unauthorized' },
      );
    expect(navigate).toHaveBeenCalledWith('/sign-in');
    expect(session.token()).toBeNull();
    expect(failure).toMatchObject({ status: 401, code: 'UNAUTHENTICATED' });
  });

  it('does not redirect when sign-in itself fails with 401', () => {
    http.post('/api/v1/auth/sign-in', {}).subscribe({ error: () => undefined });
    controller
      .expectOne('/api/v1/auth/sign-in')
      .flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(navigate).not.toHaveBeenCalled();
  });

  it('does not redirect on other errors', () => {
    http.get('/api/v1/loans').subscribe({ error: () => undefined });
    controller.expectOne('/api/v1/loans').flush({}, { status: 403, statusText: 'Forbidden' });
    expect(navigate).not.toHaveBeenCalled();
  });
});
