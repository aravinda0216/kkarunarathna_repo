import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, type Routes } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes as applicationsRoutes } from './applications.routes';
import { routes as auditLogRoutes } from './audit-log.routes';
import { routes as portfolioRoutes } from './portfolio.routes';

const PAGE = { items: [], total: 0, limit: 50, offset: 0 };
const PORTFOLIO = {
  business_date: '2026-12-12',
  active_loan_count: 1,
  total_outstanding_principal: '1.00',
  total_overdue: '0.00',
  by_product: [],
  by_bucket: [],
};

interface TabCase {
  readonly name: string;
  readonly routes: Routes;
  readonly api: string;
  readonly body: object;
  readonly text: string;
}

/** The three admin tabs are real screens now: each route loads its own data and renders its content. */
describe('admin tab routes', () => {
  const cases: TabCase[] = [
    { name: 'applications', routes: applicationsRoutes, api: '/api/v1/admin/applications', body: PAGE, text: 'No applications match these filters.' },
    { name: 'portfolio', routes: portfolioRoutes, api: '/api/v1/admin/portfolio', body: PORTFOLIO, text: 'By delinquency bucket' },
    { name: 'audit log', routes: auditLogRoutes, api: '/api/v1/admin/audit-log', body: PAGE, text: 'No audit entries for this action.' },
  ];

  for (const { name, routes, api, body, text } of cases) {
    it(`renders the ${name} screen and requests ${api}`, async () => {
      TestBed.configureTestingModule({
        providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([{ path: 'tab', children: routes }])],
      });
      const http = TestBed.inject(HttpTestingController);
      const harness = await RouterTestingHarness.create('/tab');
      http.match('/api/v1/catalogue').forEach((request) => request.flush({ policy_version: 1, products: [] }));
      http.expectOne((request) => request.url === api).flush(body);
      harness.detectChanges();
      expect((harness.routeNativeElement as HTMLElement).textContent).toContain(text);
      http.verify();
    });
  }
});
