import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { SessionService } from '../../core/auth/session.service';
import { ToolbarComponent } from '../toolbar/toolbar.component';
import { navItemsFor } from '../nav/nav-items';

/** Application frame: skip link, toolbar with role-based navigation, and the single <main> landmark. */
@Component({
  selector: 'tl-shell',
  imports: [RouterLink, RouterLinkActive, RouterOutlet, ToolbarComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <tl-toolbar>
      @if (navItems().length > 0) {
        <nav aria-label="Main navigation">
          <ul class="nav-list">
            @for (item of navItems(); track item.path) {
              <li>
                <a
                  class="nav-link"
                  [routerLink]="item.path"
                  routerLinkActive="active"
                  ariaCurrentWhenActive="page"
                  >{{ item.label }}</a
                >
              </li>
            }
          </ul>
        </nav>
      }
    </tl-toolbar>
    <main id="main-content" class="content" tabindex="-1">
      <router-outlet />
    </main>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      min-height: 100vh;
      background: var(--tl-page-bg);
      color: var(--mat-sys-on-surface);
    }
    .content {
      flex: 1 1 auto;
      box-sizing: border-box;
      width: 100%;
      max-width: 1280px;
      margin: 0 auto;
      padding: 24px;
    }
    @media (max-width: 720px) {
      .content {
        padding: 16px 12px;
      }
    }
    .content:focus {
      outline: none;
    }
    .nav-list {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .nav-link {
      display: inline-block;
      padding: 8px 12px;
      border-radius: var(--tl-radius-sm);
      color: var(--tl-on-dark-muted);
      font: var(--mat-sys-label-large);
      text-decoration: none;
    }
    .nav-link:hover {
      color: var(--tl-on-dark);
      background: rgb(255 255 255 / 10%);
    }
    .nav-link.active {
      color: var(--tl-on-dark);
      font-weight: 700;
      box-shadow: inset 0 calc(-1 * var(--tl-rule)) 0 var(--tl-accent-on-dark);
    }
    .nav-link:focus-visible {
      outline: 3px solid var(--tl-focus-on-primary);
      outline-offset: 2px;
    }
    .skip-link {
      position: absolute;
      left: 8px;
      top: -48px;
      z-index: 10;
      padding: 8px 16px;
      border-radius: var(--tl-radius-sm);
      background: var(--mat-sys-surface);
      color: var(--mat-sys-primary);
      box-shadow: var(--tl-shadow-2);
    }
    .skip-link:focus {
      top: 8px;
    }
  `,
})
export class ShellComponent {
  private readonly role = inject(SessionService).role;

  protected readonly navItems = computed(() => {
    const role = this.role();
    return role === null ? [] : navItemsFor(role);
  });
}
