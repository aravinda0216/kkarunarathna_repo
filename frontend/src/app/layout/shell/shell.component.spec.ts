import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { SessionService } from '../../core/auth/session.service';
import type { UserView } from '../../core/models/auth.models';
import { ShellComponent } from './shell.component';

const USERS: readonly UserView[] = [
  { id: 'u-applicant-1', display_name: 'Asha Verma', role: 'APPLICANT' },
  { id: 'u-operations', display_name: 'Meera Iyer', role: 'OPERATIONS' },
  { id: 'u-admin', display_name: 'Arjun Kapoor', role: 'ADMIN' },
];

function renderShellFor(user: UserView | null): HTMLElement {
  sessionStorage.clear();
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  if (user !== null) {
    TestBed.inject(SessionService).setSession('tok', user);
  }
  const fixture = TestBed.createComponent(ShellComponent);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

function navLabels(root: HTMLElement): string[] {
  return Array.from(root.querySelectorAll('nav[aria-label="Main navigation"] a')).map(
    (a) => a.textContent?.trim() ?? '',
  );
}

describe('ShellComponent navigation', () => {
  it('shows no navigation when signed out', () => {
    expect(renderShellFor(null).querySelector('nav')).toBeNull();
  });

  it.each([
    [USERS[0] as UserView, ['Apply', 'Track', 'Repay']],
    [USERS[1] as UserView, ['Repayments & EOD', 'Disbursements']],
    [USERS[2] as UserView, ['Admin Dashboard']],
  ])('shows only the entries for %o', (user, labels) => {
    expect(navLabels(renderShellFor(user))).toEqual(labels);
  });

  it('keeps a single main landmark', () => {
    expect(renderShellFor(USERS[0] as UserView).querySelectorAll('main')).toHaveLength(1);
  });
});
