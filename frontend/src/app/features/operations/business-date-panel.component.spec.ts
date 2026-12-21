import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import { BusinessDateStore } from '../../core/state/business-date.store';
import { BusinessDatePanelComponent } from './business-date-panel.component';

const URL = '/api/v1/business-date';
const VIEW = { business_date: '2026-12-12', last_eod_business_date: '2026-12-11', last_eod_run_at: '2026-12-12T09:00:00Z' };

describe('BusinessDatePanelComponent', () => {
  let fixture: ComponentFixture<BusinessDatePanelComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(BusinessDatePanelComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    http.expectOne(URL).flush(VIEW);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  const input = (): HTMLInputElement => root.querySelector('input') as HTMLInputElement;
  const advanceButton = (): HTMLButtonElement => root.querySelector('button[type="submit"]') as HTMLButtonElement;

  function type(value: string): void {
    input().value = value;
    input().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('shows the current business date and the last end-of-day run (AC1)', () => {
    expect(root.textContent).toContain('12 Dec 2026');
    expect(root.textContent).toContain('12 Dec 2026, 09:00 UTC');
    expect(root.textContent).toContain('11 Dec 2026');
  });

  it('says so when no end-of-day run has happened yet', () => {
    fixture = TestBed.createComponent(BusinessDatePanelComponent);
    fixture.detectChanges();
    http.expectOne(URL).flush({ business_date: '2026-12-12', last_eod_business_date: null, last_eod_run_at: null });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No end-of-day run yet');
  });

  it('disables Advance and shows an inline error for 0, 367, a fraction and an empty value', () => {
    for (const [value, message] of [
      ['0', 'between 1 and 366'],
      ['367', 'between 1 and 366'],
      ['2.5', 'whole number'],
      ['', 'Enter a number'],
    ] as const) {
      type(value);
      expect(advanceButton().disabled).toBe(true);
      expect(root.querySelector('mat-error')?.textContent).toContain(message);
    }
    type('30');
    expect(advanceButton().disabled).toBe(false);
    expect(root.querySelector('mat-error')).toBeNull();
  });

  it('advances by the entered days, updates the display and refreshes the toolbar store', () => {
    const store = TestBed.inject(BusinessDateStore);
    const load = vi.spyOn(store, 'load').mockImplementation(() => undefined);
    type('30');
    advanceButton().click();
    const request = http.expectOne(`${URL}/advance`);
    expect(request.request.body).toEqual({ days: 30 });
    request.flush({ ...VIEW, business_date: '2027-01-11' });
    fixture.detectChanges();
    expect(root.textContent).toContain('11 Jan 2027');
    expect(load).toHaveBeenCalled();
    expect(root.querySelector('[role="status"]')?.textContent).toContain('11 Jan 2027');
  });

  it('shows the server message when the advance fails and keeps the date', () => {
    type('30');
    advanceButton().click();
    http.expectOne(`${URL}/advance`).flush({ code: 'VALIDATION_ERROR', message: 'days out of range' }, { status: 422, statusText: 'x' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('days out of range');
    expect(root.textContent).toContain('12 Dec 2026');
  });

  it('reloads the dates on refresh()', () => {
    fixture.componentInstance.refresh();
    http.expectOne(URL).flush({ ...VIEW, last_eod_business_date: '2026-12-12' });
    fixture.detectChanges();
    expect(root.textContent).toContain('Last end-of-day business date');
  });

  it('shows an alert when the business date cannot be loaded', () => {
    fixture = TestBed.createComponent(BusinessDatePanelComponent);
    fixture.detectChanges();
    http.expectOne(URL).flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')?.textContent).toContain(
      'The business date could not be loaded',
    );
  });

  it('does not advance and marks the field touched when the form is submitted invalid', () => {
    type('0');
    (root.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone(`${URL}/advance`);
    expect(root.querySelector('mat-error')).not.toBeNull();
  });
});
