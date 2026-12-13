import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, effect, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatToolbarModule } from '@angular/material/toolbar';
import { Router, RouterLink } from '@angular/router';
import { catchError, finalize, of } from 'rxjs';
import { AuthApiService } from '../../core/api/auth-api.service';
import { SessionService } from '../../core/auth/session.service';
import { BusinessDateStore } from '../../core/state/business-date.store';
import { ROLE_LABELS } from '../../core/models/enums';

/**
 * Top bar: product title, projected navigation, and (when signed in) the business date,
 * the user's name and role, and a sign-out action.
 */
@Component({
  selector: 'tl-toolbar',
  imports: [DatePipe, MatButtonModule, MatToolbarModule, RouterLink],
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
        <div class="nav-slot"><ng-content /></div>
        <span class="spacer"></span>
        @if (user(); as current) {
          @if (businessDate(); as date) {
            <span class="business-date">
              <span class="business-date-label">Business date: </span><time [attr.datetime]="date">{{ date | date: 'd MMM y' }}</time>
            </span>
          }
          <span class="identity">
            <span class="identity-name">{{ current.display_name }}</span>
            <span class="identity-role">{{ roleLabels[current.role] }}</span>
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
      height: auto;
      min-height: 60px;
      flex-wrap: wrap;
      padding-block: 8px;
    }
    .business-date {
      padding: 4px 10px;
      border-radius: 14px;
      background: rgba(255, 255, 255, 0.14);
      font: var(--mat-sys-label-large);
      white-space: nowrap;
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
    .nav-slot {
      display: contents;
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
      font: var(--mat-sys-label-large);
      opacity: 0.85;
    }
    .sign-out {
      flex: none;
    }
    .identity-role {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    /* Narrow screens: brand and date on row one, identity and sign-out on row two. */
    @media (max-width: 479px) {
      .toolbar {
        row-gap: 6px;
      }
      .brand {
        order: 1;
      }
      .business-date {
        order: 2;
        margin-left: auto;
      }
      .business-date-label {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .spacer {
        order: 3;
        flex-basis: 100%;
        height: 0;
      }
      .identity {
        order: 4;
        flex: 1 1 0;
        overflow: hidden;
      }
      .sign-out {
        order: 5;
      }
      .nav-slot {
        display: block;
        order: 6;
        flex-basis: 100%;
      }
    }
  `,
})
export class ToolbarComponent {
  private readonly session = inject(SessionService);
  private readonly router = inject(Router);
  private readonly authApi = inject(AuthApiService);
  private readonly businessDateStore = inject(BusinessDateStore);

  protected readonly user = this.session.user;
  protected readonly businessDate = this.businessDateStore.businessDate;
  protected readonly roleLabels = ROLE_LABELS;

  constructor() {
    effect(() => {
      if (this.user() === null) {
        this.businessDateStore.clear();
      } else {
        this.businessDateStore.load();
      }
    });
  }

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
