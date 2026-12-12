import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SessionService } from '../../core/auth/session.service';
import { ToolbarComponent } from './toolbar.component';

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

  it('shows the signed-in user and signs out', () => {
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

    el.querySelector('button')?.click();
    http.expectOne('/api/v1/auth/sign-out').flush(null, { status: 500, statusText: 'err' });

    expect(session.token()).toBeNull();
    expect(navigate).toHaveBeenCalledWith('/sign-in');
  });
});
