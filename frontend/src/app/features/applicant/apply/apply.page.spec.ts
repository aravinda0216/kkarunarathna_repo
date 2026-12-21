import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { throwError } from 'rxjs';
import { ApplicationsApiService } from '../../../core/api/applications-api.service';
import { errorInterceptor } from '../../../core/http/error.interceptor';
import type { Catalogue } from '../../../core/models/catalogue.models';
import { ApplyPage } from './apply.page';
import { CATALOGUE, ME, detail, doc, must } from './apply.fixtures';

describe('ApplyPage', () => {
  let fixture: ComponentFixture<ApplyPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ApplyPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function load(catalogue: Catalogue = CATALOGUE): void {
    http.expectOne('/api/v1/catalogue').flush(catalogue);
    http.expectOne('/api/v1/auth/me').flush(ME);
    fixture.detectChanges();
  }

  function pick(name: string): void {
    must(root.querySelector<HTMLButtonElement>(`button[aria-label="Apply for ${name}"]`)).click();
    fixture.detectChanges();
  }

  function input(id: string): HTMLInputElement {
    return must(root.querySelector<HTMLInputElement>(`#${id}`));
  }

  function type(id: string, value: string): void {
    const el = input(id);
    el.value = value;
    el.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  function fillValid(): void {
    type('amount', '500000');
    type('tenure_months', '36');
    type('declared_monthly_income', '90000');
    type('pan', 'trlpa0000k');
    type('aadhaar', '8000 0000 0000');
  }

  function submit(): void {
    must(root.querySelector<HTMLButtonElement>('button[type="submit"]')).click();
    fixture.detectChanges();
  }

  it('shows one card per product with Indian-grouped money (F134)', () => {
    load();
    const cards = root.querySelectorAll('article.product-card');
    expect(cards).toHaveLength(2);
    const first = must(cards[0]).textContent ?? '';
    expect(first).toContain('Personal Loan');
    expect(first).toContain('13.50%');
    expect(first).toContain('₹50,000.00 - ₹15,00,000.00');
    expect(first).toContain('12 - 60 months');
    expect(first).toContain('₹25,000.00');
    expect(first).toContain('2 required');
  });

  it('shows an empty state when the catalogue has no products', () => {
    load({ policy_version: 1, products: [] });
    expect(root.textContent).toContain('No loan products are available right now');
  });

  it('shows an error with retry when the catalogue fails to load', () => {
    http.expectOne('/api/v1/auth/me').flush(ME);
    http.expectOne('/api/v1/catalogue').flush(
      { code: 'INTERNAL_ERROR', message: 'boom', details: {} },
      { status: 500, statusText: 'Server Error' },
    );
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')).not.toBeNull();
    must(root.querySelector<HTMLButtonElement>('button.retry')).click();
    fixture.detectChanges();
    http.expectOne('/api/v1/catalogue').flush(CATALOGUE);
    http.expectOne('/api/v1/auth/me').flush(ME);
    fixture.detectChanges();
    expect(root.querySelectorAll('article.product-card')).toHaveLength(2);
  });

  it('shows the form, prefilled profile values and the checklist after choosing a product (F135)', () => {
    load();
    pick('Personal Loan');
    expect(root.querySelector('h1')?.textContent).toContain('Personal Loan');
    for (const id of ['amount', 'tenure_months', 'declared_monthly_income', 'date_of_birth', 'pan', 'aadhaar']) {
      expect(input(id)).not.toBeNull();
    }
    expect(input('date_of_birth').value).toBe('1991-04-12');
    expect(input('declared_monthly_income').value).toBe('85000.00');
    expect(input('pan').value).toBe('');
    const checklist = Array.from(root.querySelectorAll('.checklist li span')).map((li) => li.textContent?.trim());
    expect(checklist).toEqual(['ID proof', 'Address proof']);
  });

  it('warns on out-of-range amount and tenure but keeps Submit enabled (F135, AMD-001)', () => {
    load();
    pick('Personal Loan');
    type('amount', '2000000');
    type('tenure_months', '72');
    const warnings = Array.from(root.querySelectorAll('.warning')).map((w) => w.textContent ?? '');
    expect(warnings).toHaveLength(2);
    expect(warnings[0]).toContain('₹50,000.00 - ₹15,00,000.00');
    expect(warnings[1]).toContain('12 - 60 months');
    expect(root.querySelector('[role="alert"]')).toBeNull();
    expect(must(root.querySelector<HTMLButtonElement>('button[type="submit"]')).disabled).toBe(false);
  });

  it('submits an out-of-range application so the server can record the decision', () => {
    load();
    pick('Personal Loan');
    fillValid();
    type('amount', '2000000');
    submit();
    const req = http.expectOne({ method: 'POST', url: '/api/v1/applications' });
    expect((req.request.body as { amount: string }).amount).toBe('2000000');
    req.flush(detail({ state: 'AUTO_REJECTED', documents: [] }), { status: 201, statusText: 'Created' });
  });

  it('does not call the API while required fields are invalid', () => {
    load();
    pick('Personal Loan');
    submit();
    http.expectNone('/api/v1/applications');
    expect(root.textContent).toContain('Enter your PAN');
  });

  it('shows the R-INC-01 customer message in an alert and keeps the values (F136)', () => {
    load();
    pick('Personal Loan');
    fillValid();
    type('declared_monthly_income', '18000.00');
    submit();
    const req = http.expectOne({ method: 'POST', url: '/api/v1/applications' });
    expect(req.request.body).toEqual({
      product_code: 'PERSONAL',
      amount: '500000',
      tenure_months: 36,
      declared_monthly_income: '18000.00',
      date_of_birth: '1991-04-12',
      pan: 'TRLPA0000K',
      aadhaar: '800000000000',
    });
    req.flush(
      {
        code: 'POLICY_VIOLATION',
        message: 'Application violates product policy',
        details: {
          reason_codes: ['R-INC-01'],
          customer_messages: ['Your monthly income is below the minimum required for this product.'],
        },
      },
      { status: 422, statusText: 'Unprocessable' },
    );
    fixture.detectChanges();
    const alerts = root.querySelectorAll('[role="alert"]');
    expect(alerts).toHaveLength(1);
    expect(alerts[0]?.textContent).toContain('Your monthly income is below the minimum required for this product.');
    expect(alerts[0]?.textContent).not.toContain('R-INC-01');
    expect(input('declared_monthly_income').value).toBe('18000.00');
    expect(input('amount').value).toBe('500000');
    expect(input('pan').value).toBe('trlpa0000k');
  });

  it('shows the decision, masked identifiers and an Upload control per PENDING document (F137)', () => {
    load();
    pick('Personal Loan');
    fillValid();
    submit();
    http.expectOne({ method: 'POST', url: '/api/v1/applications' }).flush(
      detail({ documents: [doc('DOC-1', 'ID proof', 'PENDING'), doc('DOC-2', 'Address proof', 'UPLOADED')] }),
      { status: 201, statusText: 'Created' },
    );
    fixture.detectChanges();
    const text = root.textContent ?? '';
    expect(text).toContain('Application submitted');
    expect(text).toContain('Good news: your application meets our lending criteria.');
    expect(text).not.toContain('INTERNAL');
    expect(text).toContain('XXXXX0000X');
    expect(text).toContain('XXXX XXXX 0000');
    expect(text).not.toContain('TRLPA0000K');
    expect(text).toContain('₹15,00,000.00');
    expect(root.querySelectorAll('button[aria-label^="Upload"]')).toHaveLength(1);
  });

  it('uploading a file changes that row to Uploaded (F137)', () => {
    load();
    pick('Personal Loan');
    fillValid();
    submit();
    http.expectOne({ method: 'POST', url: '/api/v1/applications' }).flush(detail(), {
      status: 201,
      statusText: 'Created',
    });
    fixture.detectChanges();
    const picker = must(root.querySelector<HTMLInputElement>('input[aria-label="Choose file for ID proof"]'));
    const file = new File(['%PDF'], 'id.pdf', { type: 'application/pdf' });
    Object.defineProperty(picker, 'files', { value: { item: () => file } });
    picker.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const req = http.expectOne('/api/v1/applications/APP-000021/documents/DOC-1/upload');
    expect(req.request.body).toBeInstanceOf(FormData);
    req.flush({ ...doc('DOC-1', 'ID proof', 'UPLOADED'), application_state: 'DOCS_PENDING' });
    fixture.detectChanges();
    const rows = Array.from(root.querySelectorAll('li.doc'));
    expect(rows[0]?.querySelector('.chip-text')?.textContent).toBe('Uploaded');
    expect(rows[1]?.querySelector('.chip-text')?.textContent).toBe('Pending');
    expect(root.textContent).toContain('1 of 2 documents uploaded');
  });

  it('shows an alert when an upload fails and keeps the row pending', () => {
    load();
    pick('Personal Loan');
    fillValid();
    submit();
    http.expectOne({ method: 'POST', url: '/api/v1/applications' }).flush(detail(), { status: 201, statusText: 'Created' });
    fixture.detectChanges();
    const picker = must(root.querySelector<HTMLInputElement>('input[aria-label="Choose file for ID proof"]'));
    Object.defineProperty(picker, 'files', { value: { item: () => new File(['x'], 'id.exe') } });
    picker.dispatchEvent(new Event('change'));
    http.expectOne('/api/v1/applications/APP-000021/documents/DOC-1/upload').flush(
      { code: 'VALIDATION_ERROR', message: 'Unsupported file type', details: {} },
      { status: 422, statusText: 'Unprocessable' },
    );
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Unsupported file type');
    expect(root.querySelector('li.doc .chip-text')?.textContent).toBe('Pending');
  });

  it('returns to the catalogue from the form', () => {
    load();
    pick('Vehicle Loan');
    must(root.querySelector<HTMLButtonElement>('button.back')).click();
    fixture.detectChanges();
    expect(root.querySelectorAll('article.product-card')).toHaveLength(2);
  });

  describe('submission failures', () => {
    function submitFailing(body: object, status: number): void {
      load();
      pick('Personal Loan');
      fillValid();
      submit();
      http
        .expectOne({ method: 'POST', url: '/api/v1/applications' })
        .flush(body, { status, statusText: 'Error' });
      fixture.detectChanges();
    }

    it('falls back to a generic message when a policy violation carries no customer messages', () => {
      submitFailing({ code: 'POLICY_VIOLATION', message: 'violates', details: {} }, 422);
      const alert = must(root.querySelector('[data-violation]'));
      expect(alert.textContent).toContain('No application was created');
      expect(alert.querySelectorAll('li')).toHaveLength(1);
    });

    it('maps server field errors onto their controls and ignores unknown fields', () => {
      submitFailing(
        {
          code: 'VALIDATION_ERROR',
          message: 'invalid',
          details: { errors: [{ field: 'pan', message: 'PAN is not valid' }, { field: 'nope', message: 'x' }] },
        },
        422,
      );
      expect(root.textContent).toContain('PAN is not valid');
      expect(input('pan').classList).toContain('ng-invalid');
      expect(root.querySelector('tl-error-alert')).toBeNull();
    });

    it('shows the error alert when no server field matches a control', () => {
      submitFailing(
        { code: 'VALIDATION_ERROR', message: 'Bad input', details: { errors: [{ field: 'nope', message: 'x' }] } },
        422,
      );
      expect(root.querySelector('tl-error-alert')?.textContent).toContain('Bad input');
    });

    it('shows a generic message for a non-API failure and re-enables Submit', () => {
      load();
      pick('Personal Loan');
      fillValid();
      vi.spyOn(TestBed.inject(ApplicationsApiService), 'submit').mockReturnValue(throwError(() => new Error('boom')));
      submit();
      fixture.detectChanges();
      expect(root.querySelector('tl-error-alert')?.textContent).toContain('Something went wrong. Please try again.');
      expect(root.querySelector('tl-error-alert')).not.toBeNull();
      expect(must(root.querySelector<HTMLButtonElement>('button[type="submit"]')).disabled).toBe(false);
    });
  });

  it('starts another application from the result screen', () => {
    load();
    pick('Personal Loan');
    fillValid();
    submit();
    http.expectOne({ method: 'POST', url: '/api/v1/applications' }).flush(detail(), { status: 201, statusText: 'Created' });
    fixture.detectChanges();
    must(Array.from(root.querySelectorAll<HTMLButtonElement>('button')).find((b) => b.textContent?.includes('Apply for another loan'))).click();
    fixture.detectChanges();
    expect(root.querySelectorAll('article.product-card')).toHaveLength(2);
  });
});
