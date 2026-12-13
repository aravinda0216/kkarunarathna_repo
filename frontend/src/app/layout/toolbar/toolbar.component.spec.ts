import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SessionService } from '../../core/auth/session.service';
import { ToolbarComponent } from './toolbar.component';

const BUSINESS_DATE = {
  business_date: '2026-12-12',
  last_eod_business_date: null,
  last_eod_run_at: null,
};

describe('ToolbarComponent', () => {
  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
  });

  it('shows only the title when signed out', () => {
    const fixture = TestBed.createComponent(ToolbarComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('TrueLend');
    expect(el.querySelector('button')).toBeNull();
  });

  it('shows the signed-in user, role and business date, and signs out', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok', { id: 'u1', display_name: 'Asha Rao', role: 'UNDERWRITER' });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ToolbarComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Asha Rao');
    expect(el.textContent).toContain('Underwriter');
    http.expectOne('/api/v1/business-date').flush(BUSINESS_DATE);
    fixture.detectChanges();
    expect(el.querySelector('time')?.textContent?.trim()).toBe('12 Dec 2026');
    expect(el.textContent).toContain('Business date:');

    el.querySelector('button')?.click();
    http.expectOne('/api/v1/auth/sign-out').flush(null, { status: 500, statusText: 'err' });

    expect(session.token()).toBeNull();
    expect(navigate).toHaveBeenCalledWith('/sign-in');
  });

  it('calls the sign-out endpoint, clears the token and hides the identity', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok', { id: 'u-admin', display_name: 'Arjun Kapoor', role: 'ADMIN' });
    vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ToolbarComponent);
    fixture.detectChanges();
    http.expectOne('/api/v1/business-date').flush(BUSINESS_DATE);
    const el = fixture.nativeElement as HTMLElement;

    el.querySelector('button')?.click();
    http.expectOne('/api/v1/auth/sign-out').flush(null, { status: 204, statusText: 'No Content' });
    fixture.detectChanges();

    expect(session.token()).toBeNull();
    expect(sessionStorage.getItem('truelend.session')).toBeNull();
    expect(el.textContent).not.toContain('Arjun Kapoor');
    expect(el.textContent).not.toContain('Business date');
  });

  it('keeps the toolbar usable when the business date cannot be loaded', () => {
    TestBed.inject(SessionService).setSession('tok', {
      id: 'u-admin',
      display_name: 'Arjun Kapoor',
      role: 'ADMIN',
    });
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ToolbarComponent);
    fixture.detectChanges();
    http.expectOne('/api/v1/business-date').flush(null, { status: 500, statusText: 'err' });
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Arjun Kapoor');
    expect(el.textContent).not.toContain('Business date');
  });
});
