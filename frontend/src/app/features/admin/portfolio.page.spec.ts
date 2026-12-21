import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { PortfolioView } from '../../core/models/operations.models';
import { PortfolioPage } from './portfolio.page';
import { routes } from './portfolio.routes';

const PORTFOLIO: PortfolioView = {
  business_date: '2026-12-12',
  active_loan_count: 5,
  total_outstanding_principal: '2554629.74',
  total_overdue: '144407.43',
  by_product: [
    { product_code: 'PERSONAL', product_name: 'Personal Loan', loan_count: 2, outstanding_principal: '754629.74' },
    { product_code: 'VEHICLE', product_name: 'Vehicle Loan', loan_count: 2, outstanding_principal: '1400000.00' },
    { product_code: 'EDUCATION', product_name: 'Education Loan', loan_count: 1, outstanding_principal: '400000.00' },
  ],
  by_bucket: [
    { bucket: 'CURRENT', loan_count: 1, outstanding_principal: '465587.84' },
    { bucket: 'DPD_30', loan_count: 1, outstanding_principal: '800000.00' },
    { bucket: 'DPD_60', loan_count: 1, outstanding_principal: '600000.00' },
    { bucket: 'DPD_90', loan_count: 1, outstanding_principal: '400000.00' },
    { bucket: 'NPA', loan_count: 1, outstanding_principal: '289041.90' },
  ],
};

describe('PortfolioPage', () => {
  let fixture: ComponentFixture<PortfolioPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PortfolioPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function load(view: PortfolioView = PORTFOLIO): void {
    http.expectOne('/api/v1/admin/portfolio').flush(view);
    fixture.detectChanges();
  }

  const cells = (selector: string): string[] =>
    Array.from(root.querySelectorAll(selector)).map((el) => {
      const parts = Array.from(el.querySelectorAll('th, td'));
      const texts = parts.length > 0 ? parts.map((cell) => cell.textContent ?? '') : [el.textContent ?? ''];
      return texts.join(' ').replace(/\s+/g, ' ').trim();
    });

  it('is the default route of the portfolio tab', () => {
    expect(routes[0]?.component).toBe(PortfolioPage);
    load();
  });

  it('shows a loading status first', () => {
    expect(root.querySelector('.loading')?.getAttribute('role')).toBe('status');
    load();
  });

  it('shows the totals in Indian rupee format (AC1)', () => {
    load();
    expect(cells('.stat .value')).toEqual(['5', '₹25,54,629.74', '₹1,44,407.43']);
    expect(root.textContent).toContain('12 Dec 2026');
  });

  it('shows loans and outstanding principal per bucket with text labels, in order (AC1, AC2)', () => {
    load();
    const rows = cells('table.by-bucket tbody tr');
    expect(rows).toEqual([
      'Current 0 days 1 ₹4,65,587.84',
      'DPD-30 1-30 days 1 ₹8,00,000.00',
      'DPD-60 31-60 days 1 ₹6,00,000.00',
      'DPD-90 61-90 days 1 ₹4,00,000.00',
      'NPA over 90 days 1 ₹2,89,041.90',
    ]);
    expect(cells('table.by-bucket tfoot tr')).toEqual(['Total 5 ₹25,54,629.74']);
  });

  it('shows every bucket even when the API omits one', () => {
    load({ ...PORTFOLIO, by_bucket: [PORTFOLIO.by_bucket[0] as PortfolioView['by_bucket'][number]] });
    const rows = cells('table.by-bucket tbody tr');
    expect(rows).toHaveLength(5);
    expect(rows[4]).toBe('NPA over 90 days 0 ₹0.00');
  });

  it('shows loans and outstanding principal per product (AC1)', () => {
    load();
    expect(cells('table.by-product tbody tr')).toEqual([
      'Personal Loan 2 ₹7,54,629.74',
      'Vehicle Loan 2 ₹14,00,000.00',
      'Education Loan 1 ₹4,00,000.00',
    ]);
    expect(cells('table.by-product tfoot tr')).toEqual(['Total 5 ₹25,54,629.74']);
  });

  it('pairs each chart with its data table and hides the chart from assistive technology (AC2)', () => {
    load();
    const charts = Array.from(root.querySelectorAll('.bar-chart'));
    expect(charts).toHaveLength(2);
    for (const chart of charts) {
      expect(chart.getAttribute('aria-hidden')).toBe('true');
      expect(chart.closest('section')?.querySelector('table caption')?.textContent).toContain('same data as the chart');
    }
    expect(cells('.bar-chart:first-of-type .bar-label')).toContain('DPD-30');
    const widths = Array.from(root.querySelectorAll<HTMLElement>('.by-bucket-chart .bar-fill')).map((el) => el.style.width);
    expect(widths[1]).toBe('100%');
    expect(widths[0]).toBe('58.19%');
  });

  it('shows an empty state when there are no active loans', () => {
    load({ ...PORTFOLIO, active_loan_count: 0, total_outstanding_principal: '0.00', total_overdue: '0.00', by_product: [], by_bucket: [] });
    expect(root.querySelector('table')).toBeNull();
    expect(root.querySelector('h2')?.textContent).toContain('No active loans in the portfolio');
  });

  it('shows an alert with retry when the portfolio cannot be loaded', () => {
    http.expectOne('/api/v1/admin/portfolio').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    load();
    expect(root.querySelector('table')).not.toBeNull();
  });
});
