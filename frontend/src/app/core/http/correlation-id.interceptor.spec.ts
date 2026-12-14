import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { correlationIdInterceptor } from './correlation-id.interceptor';

describe('correlationIdInterceptor', () => {
  let http: HttpClient;
  let controller: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([correlationIdInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    controller = TestBed.inject(HttpTestingController);
  });

  it('adds a fresh X-Correlation-ID per request', () => {
    http.get('/a').subscribe();
    http.get('/b').subscribe();
    const first = controller.expectOne('/a').request.headers.get('X-Correlation-ID');
    const second = controller.expectOne('/b').request.headers.get('X-Correlation-ID');
    expect(first).toMatch(/^[0-9a-f-]{36}$/);
    expect(second).not.toBe(first);
  });

  it('keeps an explicit correlation id', () => {
    http.get('/a', { headers: { 'X-Correlation-ID': 'fixed-1' } }).subscribe();
    const req = controller.expectOne('/a');
    expect(req.request.headers.get('X-Correlation-ID')).toBe('fixed-1');
  });
});
