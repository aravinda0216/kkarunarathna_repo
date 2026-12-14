import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SessionService } from '../../core/auth/session.service';
import { ROLE_HOME } from '../../core/auth/role-home';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { UserPage, UserView } from '../../core/models/auth.models';
import { SignInPage } from './sign-in.page';

const SEEDED_USERS: readonly UserView[] = [
  { id: 'u-applicant-1', display_name: 'Asha Verma', role: 'APPLICANT' },
  { id: 'u-applicant-2', display_name: 'Rohan Mehta', role: 'APPLICANT' },
  { id: 'u-policy-manager', display_name: 'Priya Nair', role: 'POLICY_MANAGER' },
  { id: 'u-underwriter', display_name: 'Vikram Rao', role: 'UNDERWRITER' },
  { id: 'u-operations', display_name: 'Meera Iyer', role: 'OPERATIONS' },
  { id: 'u-admin', display_name: 'Arjun Kapoor', role: 'ADMIN' },
];

const USER_PAGE: UserPage = { items: [...SEEDED_USERS], total: SEEDED_USERS.length, limit: 50, offset: 0 };
const TOKEN = 'Xk3v9QmT2pLr8sWd0aYf6HnB1cJu4ZeG7oRi5tNq_Ew';

describe('SignInPage', () => {
  let fixture: ComponentFixture<SignInPage>;
  let http: HttpTestingController;
  let navigate: ReturnType<typeof vi.spyOn>;
  let root: HTMLElement;

  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fixture = TestBed.createComponent(SignInPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  function loadUsers(page: UserPage = USER_PAGE): void {
    http.expectOne((req) => req.url === '/api/v1/auth/users').flush(page);
    fixture.detectChanges();
  }

  function choose(name: string): void {
    const radio = Array.from(root.querySelectorAll<HTMLInputElement>('input[type="radio"]')).find(
      (input) => input.closest('label')?.textContent?.includes(name),
    );
    radio?.click();
    fixture.detectChanges();
  }

  function submit(): void {
    root.querySelector<HTMLButtonElement>('button[type="submit"]')?.click();
    fixture.detectChanges();
  }

  it('lists every seeded user with display name and role label (F050)', () => {
    loadUsers();
    const options = Array.from(root.querySelectorAll('input[type="radio"]'));
    expect(options).toHaveLength(USER_PAGE.total);
    const text = root.textContent ?? '';
    for (const user of SEEDED_USERS) {
      expect(text).toContain(user.display_name);
    }
    for (const label of ['Applicant', 'Policy manager', 'Underwriter', 'Operations', 'Administrator']) {
      expect(text).toContain(label);
    }
  });

  it('has a heading and an accessible group of options', () => {
    loadUsers();
    expect(root.querySelector('h1')?.textContent).toContain('Sign in as');
    expect(root.querySelector('fieldset legend')).not.toBeNull();
  });

  it('asks the user to select someone before signing in', () => {
    loadUsers();
    submit();
    http.expectNone('/api/v1/auth/sign-in');
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Select a user to continue');
  });

  it.each(SEEDED_USERS.map((user) => [user.display_name, user] as const))(
    'signs in as %s, stores the token and opens the role home (F051)',
    (name, user) => {
      loadUsers();
      choose(name);
      submit();
      const request = http.expectOne('/api/v1/auth/sign-in');
      expect(request.request.body).toEqual({ user_id: user.id });
      request.flush({ token: TOKEN, token_type: 'Bearer', user });

      const session = TestBed.inject(SessionService);
      expect(session.token()).toBe(TOKEN);
      expect(session.user()).toEqual(user);
      expect(navigate).toHaveBeenCalledWith(ROLE_HOME[user.role]);
    },
  );

  it('titles the no-selection alert as a sign-in failure, not with the button label', () => {
    loadUsers();
    submit();
    const alert = root.querySelector('[role="alert"]');
    expect(alert?.querySelector('.alert-title')?.textContent?.trim()).toBe("Couldn't sign in");
    expect(alert?.textContent).toContain('Select a user to continue');
  });

  it('never renders the token', () => {
    loadUsers();
    choose('Asha Verma');
    submit();
    http
      .expectOne('/api/v1/auth/sign-in')
      .flush({ token: TOKEN, token_type: 'Bearer', user: SEEDED_USERS[0] });
    fixture.detectChanges();
    expect(root.textContent).not.toContain(TOKEN);
  });

  it('shows an error and stays signed out when sign-in fails', () => {
    loadUsers();
    choose('Vikram Rao');
    submit();
    http.expectOne('/api/v1/auth/sign-in').flush(
      { code: 'NOT_FOUND', message: 'User not found.', details: {}, correlation_id: 'c-1' },
      { status: 404, statusText: 'Not Found' },
    );
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('User not found.');
    expect(TestBed.inject(SessionService).token()).toBeNull();
    expect(navigate).not.toHaveBeenCalled();
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(false);
  });

  it('ignores a second submit while a sign-in is in flight', () => {
    loadUsers();
    choose('Meera Iyer');
    submit();
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);
    submit();
    root.querySelector('form')?.dispatchEvent(new Event('submit', { cancelable: true }));
    fixture.detectChanges();
    http.expectOne('/api/v1/auth/sign-in');
  });

  it('shows an alert with a retry when the users cannot be loaded', () => {
    http.expectOne((req) => req.url === '/api/v1/auth/users').error(new ProgressEvent('error'));
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Could not load users');
    expect(root.querySelectorAll('input[type="radio"]')).toHaveLength(0);
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);

    Array.from(root.querySelectorAll('button'))
      .find((button) => button.textContent?.includes('Retry'))
      ?.click();
    loadUsers();
    expect(root.querySelectorAll('input[type="radio"]')).toHaveLength(USER_PAGE.total);
    expect(root.querySelector('[role="alert"]')).toBeNull();
  });
});
