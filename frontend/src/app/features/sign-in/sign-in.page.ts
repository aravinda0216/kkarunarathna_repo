import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { Router } from '@angular/router';
import { AuthApiService } from '../../core/api/auth-api.service';
import { roleHome } from '../../core/auth/role-home';
import { SessionService } from '../../core/auth/session.service';
import type { UserView } from '../../core/models/auth.models';
import { ROLE_LABELS } from '../../core/models/enums';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';

const LOAD_FAILED_MESSAGE = 'The service is unavailable. Check that the backend is running and try again.';
const NO_SELECTION_MESSAGE = 'Select a user to continue';

/** Passwordless identity picker: choose a seeded user, receive a token, land on the role home. */
@Component({
  selector: 'tl-sign-in-page',
  imports: [ErrorAlertComponent, MatButtonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './sign-in.page.html',
  styleUrl: './sign-in.page.scss',
})
export class SignInPage {
  private readonly authApi = inject(AuthApiService);
  private readonly session = inject(SessionService);
  private readonly router = inject(Router);

  protected readonly roleLabels = ROLE_LABELS;
  protected readonly users = signal<readonly UserView[]>([]);
  protected readonly isLoading = signal(true);
  protected readonly loadFailed = signal(false);
  protected readonly selectedId = signal<string | null>(null);
  protected readonly isSigningIn = signal(false);
  protected readonly submitError = signal<string | null>(null);

  constructor() {
    this.loadUsers();
  }

  protected loadUsers(): void {
    this.isLoading.set(true);
    this.loadFailed.set(false);
    this.authApi.listUsers().subscribe({
      next: (page) => {
        this.users.set(page.items);
        this.isLoading.set(false);
      },
      error: () => {
        this.loadFailed.set(true);
        this.isLoading.set(false);
      },
    });
  }

  protected select(userId: string): void {
    this.selectedId.set(userId);
    this.submitError.set(null);
  }

  protected initials(displayName: string): string {
    return displayName
      .split(/\s+/)
      .map((part) => part.charAt(0))
      .join('')
      .toUpperCase();
  }

  protected signIn(): void {
    const userId = this.selectedId();
    if (this.isSigningIn()) {
      return;
    }
    if (userId === null) {
      this.submitError.set(NO_SELECTION_MESSAGE);
      return;
    }
    this.isSigningIn.set(true);
    this.submitError.set(null);
    this.authApi.signIn({ user_id: userId }).subscribe({
      next: (response) => {
        this.session.setSession(response.token, response.user);
        void this.router.navigateByUrl(roleHome(response.user.role));
      },
      error: (error: unknown) => {
        this.submitError.set(error instanceof Error ? error.message : 'Sign-in failed. Please try again.');
        this.isSigningIn.set(false);
      },
    });
  }

  protected readonly loadFailedMessage = LOAD_FAILED_MESSAGE;
}
