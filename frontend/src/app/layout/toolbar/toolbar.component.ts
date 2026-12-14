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
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" focusable="false">
              <path
                fill="currentColor"
                d="M12 2 2 7v2h20V7L12 2zm-7 9v7H3v2h18v-2h-2v-7h-2v7h-3v-7h-2v7H8v-7H5z"
              />
            </svg>
          </span>
          <span class="wordmark"><span class="wordmark-light">True</span>Lend</span>
        </a>
        <div class="nav-slot"><ng-content /></div>
        <span class="spacer"></span>
        @if (user(); as current) {
          @if (businessDate(); as date) {
            <span class="business-date">
              <span class="business-date-label">Business date: </span
              ><time class="tl-num" [attr.datetime]="date">{{ date | date: 'd MMM y' }}</time>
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
      --mat-toolbar-container-background-color: transparent;
      --mat-toolbar-container-text-color: var(--tl-on-dark);
      --mat-button-text-label-text-color: var(--tl-on-dark);
      position: relative;
      z-index: 5;
      flex-wrap: wrap;
      height: auto;
      min-height: 64px;
      padding-block: 8px;
      background: var(--tl-toolbar-gradient);
      color: var(--tl-on-dark);
      border-bottom: var(--tl-rule) solid var(--tl-accent);
      box-shadow: var(--tl-shadow-1);
    }
    .toolbar :focus-visible {
      outline: 3px solid var(--tl-focus-on-primary);
      outline-offset: 2px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      border-radius: var(--tl-radius-sm);
      color: inherit;
      text-decoration: none;
    }
    .brand-mark {
      display: grid;
      place-items: center;
      width: 34px;
      height: 34px;
      border-radius: var(--tl-radius-sm);
      background: rgb(255 255 255 / 12%);
      box-shadow: inset 0 -2px 0 var(--tl-accent-on-dark);
      color: var(--tl-accent-on-dark);
    }
    .brand-mark svg {
      width: 22px;
      height: 22px;
    }
    .wordmark {
      font: var(--tl-font-section);
      font-size: 1.3rem;
      letter-spacing: var(--tl-tracking-tight);
    }
    .wordmark-light {
      font-weight: 400;
    }
    .nav-slot {
      display: contents;
    }
    .spacer {
      flex: 1 1 auto;
    }
    .business-date {
      padding: 4px 12px;
      border: 1px solid rgb(255 255 255 / 28%);
      border-radius: var(--tl-radius-sm);
      color: var(--tl-on-dark-muted);
      font: var(--mat-sys-label-large);
      white-space: nowrap;
    }
    .business-date time {
      color: var(--tl-on-dark);
      font-weight: 700;
    }
    .identity {
      display: flex;
      flex-direction: column;
      min-width: 0;
      padding-left: 12px;
      border-left: 1px solid rgb(255 255 255 / 20%);
      line-height: 1.2;
    }
    .identity-name {
      overflow: hidden;
      font: var(--mat-sys-label-large);
      font-weight: 700;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .identity-role {
      overflow: hidden;
      color: var(--tl-accent-on-dark);
      font: var(--mat-sys-label-large);
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .sign-out {
      flex: none;
      border: 1px solid rgb(255 255 255 / 60%);
    }
    /* Narrow screens: brand and date on row one, identity and sign-out on row two, nav last. */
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
        padding-left: 0;
        border-left: 0;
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
