import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { AdminApiService } from './admin-api.service';
import { apiUrl, toParams } from './api-http';
import { ApplicationsApiService } from './applications-api.service';
import { AuthApiService } from './auth-api.service';
import { BusinessDateApiService } from './business-date-api.service';
import { CatalogueApiService } from './catalogue-api.service';
import { DocumentsApiService } from './documents-api.service';
import { LoansApiService } from './loans-api.service';
import { OperationsApiService } from './operations-api.service';
import { PolicyApiService } from './policy-api.service';
import { UnderwritingApiService } from './underwriting-api.service';

describe('API clients', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  /** Asserts the single outstanding request, then answers it. */
  function expectCall(method: string, url: string, query = ''): { body: unknown } {
    const req = http.expectOne(
      (r) => r.method === method && r.url === url && r.params.toString() === query,
    );
    req.flush(null);
    return { body: req.request.body };
  }

  it('builds URLs and params', () => {
    expect(apiUrl('/x')).toBe('/api/v1/x');
    const params = toParams({ a: 1, b: ['x', 'y'], c: undefined, d: null, e: true });
    expect(params.toString()).toBe('a=1&b=x&b=y&e=true');
    expect(toParams().keys()).toEqual([]);
  });

  it('AuthApiService', () => {
    const api = TestBed.inject(AuthApiService);
    api.listUsers({ limit: 10 }).subscribe();
    expectCall('GET', '/api/v1/auth/users', 'limit=10');
    api.listUsers().subscribe();
    expectCall('GET', '/api/v1/auth/users');
    api.signIn({ user_id: 'u1' }).subscribe();
    expect(expectCall('POST', '/api/v1/auth/sign-in').body).toEqual({ user_id: 'u1' });
    api.signOut().subscribe();
    expectCall('POST', '/api/v1/auth/sign-out');
    api.me().subscribe();
    expectCall('GET', '/api/v1/auth/me');
  });

  it('BusinessDateApiService and OperationsApiService and CatalogueApiService', () => {
    const date = TestBed.inject(BusinessDateApiService);
    date.get().subscribe();
    expectCall('GET', '/api/v1/business-date');
    date.advance({ days: 1 }).subscribe();
    expect(expectCall('POST', '/api/v1/business-date/advance').body).toEqual({ days: 1 });
    TestBed.inject(OperationsApiService).runEndOfDay().subscribe();
    expectCall('POST', '/api/v1/operations/eod');
    TestBed.inject(CatalogueApiService).get().subscribe();
    expectCall('GET', '/api/v1/catalogue');
  });

  it('PolicyApiService', () => {
    const api = TestBed.inject(PolicyApiService);
    api.list({ offset: 5 }).subscribe();
    expectCall('GET', '/api/v1/policies', 'offset=5');
    api.list().subscribe();
    expectCall('GET', '/api/v1/policies');
    api.publish({ document: {}, change_note: 'n' } as never).subscribe();
    expectCall('POST', '/api/v1/policies');
    api.getActive().subscribe();
    expectCall('GET', '/api/v1/policies/active');
    api.validate({ document: {} }).subscribe();
    expectCall('POST', '/api/v1/policies/validate');
    api.getEditorMetadata().subscribe();
    expectCall('GET', '/api/v1/policies/editor-metadata');
    api.getVersion(3).subscribe();
    expectCall('GET', '/api/v1/policies/3');
  });

  it('ApplicationsApiService', () => {
    const api = TestBed.inject(ApplicationsApiService);
    api.submit({} as never).subscribe();
    expectCall('POST', '/api/v1/applications');
    api.list({ status: ['SCORED', 'DOCS_PENDING'], product: 'PERSONAL' }).subscribe();
    expectCall('GET', '/api/v1/applications', 'status=SCORED&status=DOCS_PENDING&product=PERSONAL');
    api.list().subscribe();
    expectCall('GET', '/api/v1/applications');
    api.get('APP-1').subscribe();
    expectCall('GET', '/api/v1/applications/APP-1');
  });

  it('DocumentsApiService', () => {
    const api = TestBed.inject(DocumentsApiService);
    const file = new File(['x'], 'a.pdf', { type: 'application/pdf' });
    api.upload('APP-1', 'D-1', file).subscribe();
    const body = expectCall('POST', '/api/v1/applications/APP-1/documents/D-1/upload').body;
    expect(body).toBeInstanceOf(FormData);
    api.verify('APP-1', 'D-1').subscribe();
    expectCall('POST', '/api/v1/applications/APP-1/documents/D-1/verify');
    api.reject('APP-1', 'D-1', { reason: 'blurry' } as never).subscribe();
    expectCall('POST', '/api/v1/applications/APP-1/documents/D-1/reject');
  });

  it('UnderwritingApiService', () => {
    const api = TestBed.inject(UnderwritingApiService);
    api.queue({ status: ['MANUAL_REVIEW'] }).subscribe();
    expectCall('GET', '/api/v1/underwriting/queue', 'status=MANUAL_REVIEW');
    api.queue().subscribe();
    expectCall('GET', '/api/v1/underwriting/queue');
    api.requestReupload('APP-1', {} as never).subscribe();
    expectCall('POST', '/api/v1/applications/APP-1/request-reupload');
    api.reject('APP-1', {} as never).subscribe();
    expectCall('POST', '/api/v1/applications/APP-1/reject');
    api.approve('APP-1').subscribe();
    expectCall('POST', '/api/v1/applications/APP-1/approve');
  });

  it('LoansApiService', () => {
    const api = TestBed.inject(LoansApiService);
    api.list({ bucket: ['NPA'], q: 'asha' }).subscribe();
    expectCall('GET', '/api/v1/loans', 'bucket=NPA&q=asha');
    api.list().subscribe();
    expectCall('GET', '/api/v1/loans');
    api.get('LN-1').subscribe();
    expectCall('GET', '/api/v1/loans/LN-1');
    api.schedule('LN-1').subscribe();
    expectCall('GET', '/api/v1/loans/LN-1/schedule');
    api.listRepayments('LN-1', { limit: 5 }).subscribe();
    expectCall('GET', '/api/v1/loans/LN-1/repayments', 'limit=5');
    api.listRepayments('LN-1').subscribe();
    expectCall('GET', '/api/v1/loans/LN-1/repayments');
    api.postRepayment('LN-1', { amount: '10.00' }).subscribe();
    expect(expectCall('POST', '/api/v1/loans/LN-1/repayments').body).toEqual({ amount: '10.00' });
    api.listPendingDisbursements({ limit: 1 }).subscribe();
    expectCall('GET', '/api/v1/disbursements/pending', 'limit=1');
    api.listPendingDisbursements().subscribe();
    expectCall('GET', '/api/v1/disbursements/pending');
    api.disburse('LN-1', { funding_source: 'NEFT-STUB' } as never).subscribe();
    expectCall('POST', '/api/v1/loans/LN-1/disburse');
  });

  it('AdminApiService', () => {
    const api = TestBed.inject(AdminApiService);
    api.listApplications({ product: 'HOME' }).subscribe();
    expectCall('GET', '/api/v1/admin/applications', 'product=HOME');
    api.listApplications().subscribe();
    expectCall('GET', '/api/v1/admin/applications');
    api.override('APP-1', {} as never).subscribe();
    expectCall('POST', '/api/v1/admin/applications/APP-1/override');
    api.portfolio().subscribe();
    expectCall('GET', '/api/v1/admin/portfolio');
    api.auditLog({ action: 'EOD_RUN' }).subscribe();
    expectCall('GET', '/api/v1/admin/audit-log', 'action=EOD_RUN');
    api.auditLog().subscribe();
    expectCall('GET', '/api/v1/admin/audit-log');
  });
});
