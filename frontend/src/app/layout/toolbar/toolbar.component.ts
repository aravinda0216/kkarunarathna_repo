import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatToolbarModule } from '@angular/material/toolbar';
import { Router, RouterLink } from '@angular/router';
import { catchError, finalize, of } from 'rxjs';
import { AuthApiService } from '../../core/api/auth-api.service';
import { SessionService } from '../../core/auth/session.service';
import { ROLE_LABELS } from '../../core/models/enums';

/** Top bar: product title, and the signed-in user with a sign-out action when a session exists. */
@Component({
  selector: 'tl-toolbar',
  imports: [MatButtonModule, MatToolbarModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header>
      <mat-toolbar class="toolbar">
        <a class="brand" routerLink="/">
          <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path
              fill="currentColor"
              d="M12 2 2 7v2h20V7L12 2zm-7 9v7H3v2h18v-2h-2v-7h-2v7h-3v-7h-2v7H8v-7H5z"
            />
          </svg>
          <span>TrueLend</span>
        </a>
        <span class="spacer"></span>
        @if (user(); as current) {
          <span class="identity">
            <span class="identity-name">{{ current.display_name }}</span>
            <span class="identity-role">{{ roleLabel() }}</span>
          </span>
          <button mat-button class="sign-out" type="button" (click)="signOut()">Sign out</button>
        }
      </mat-toolbar>
    </header>
  `,
  styles: `
    .toolbar {
      gap: 12px;
      --mat-toolbar-container-background-color: var(--mat-sys-primary);
      --mat-toolbar-container-text-color: var(--mat-sys-on-primary);
      --mat-button-text-label-text-color: var(--mat-sys-on-primary);
      background: var(--mat-sys-primary);
      color: var(--mat-sys-on-primary);
      box-shadow: 0 1px 2px rgba(16, 24, 40, 0.12), 0 1px 3px rgba(16, 24, 40, 0.08);
      position: relative;
      z-index: 5;
    }
    .toolbar :focus-visible {
      outline: 3px solid var(--tl-focus-on-primary);
      outline-offset: 2px;
    }
    .sign-out {
      border: 1px solid rgba(255, 255, 255, 0.7);
      border-radius: 4px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 1.25rem;
      font-weight: 600;
      letter-spacing: 0.2px;
      color: inherit;
      text-decoration: none;
      border-radius: 4px;
    }
    .brand svg {
      width: 26px;
      height: 26px;
    }
    .spacer {
      flex: 1 1 auto;
    }
    .identity {
      display: flex;
      flex-direction: column;
      line-height: 1.2;
      min-width: 0;
    }
    .identity-name {
      font: var(--mat-sys-label-large);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .identity-role {
      font: var(--mat-sys-label-medium);
    }
  `,
})
export class ToolbarComponent {
  private readonly session = inject(SessionService);
  private readonly router = inject(Router);
  private readonly authApi = inject(AuthApiService);

  protected readonly user = this.session.user;
  protected readonly roleLabel = computed(() => {
    const current = this.user();
    return current === null ? '' : ROLE_LABELS[current.role];
  });

  protected signOut(): void {
    this.authApi
      .signOut()
      .pipe(
        catchError(() => of(undefined)),
        finalize(() => {
          this.session.clear();
          void this.router.navigateByUrl('/sign-in');
        }),
      )
      .subscribe();
  }
}
