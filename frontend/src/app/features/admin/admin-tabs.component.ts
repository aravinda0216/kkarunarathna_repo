import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { PageHeaderComponent } from '../../shared/components/page-header.component';

interface AdminTab {
  readonly path: string;
  readonly label: string;
  readonly exact: boolean;
}

const ADMIN_TABS: readonly AdminTab[] = [
  { path: '/admin', label: 'Applications', exact: true },
  { path: '/admin/portfolio', label: 'Portfolio', exact: false },
  { path: '/admin/audit-log', label: 'Audit log', exact: false },
];

/** Landing frame for /admin: tab navigation over the applications, portfolio and audit views. */
@Component({
  selector: 'tl-admin-tabs',
  imports: [PageHeaderComponent, RouterLink, RouterLinkActive, RouterOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header title="Administration" subtitle="Applications, portfolio and audit trail" />
    <nav class="tabs" aria-label="Admin views">
      @for (tab of tabs; track tab.path) {
        <a
          class="tab"
          [routerLink]="tab.path"
          routerLinkActive="active"
          ariaCurrentWhenActive="page"
          [routerLinkActiveOptions]="{ exact: tab.exact }"
          >{{ tab.label }}</a
        >
      }
    </nav>
    <router-outlet />
  `,
  styles: `
    .tabs {
      display: flex;
      overflow-x: auto;
      margin-bottom: 16px;
      border-bottom: 1px solid var(--mat-sys-outline-variant);
    }
    .tab {
      padding: 12px 20px;
      border-bottom: 3px solid transparent;
      color: var(--mat-sys-on-surface-variant);
      font: var(--mat-sys-label-large);
      text-decoration: none;
      white-space: nowrap;
    }
    .tab:hover {
      background: var(--mat-sys-surface-container);
    }
    .tab.active {
      border-bottom-color: var(--mat-sys-primary);
      color: var(--mat-sys-primary);
    }
  `,
})
export class AdminTabsComponent {
  protected readonly tabs = ADMIN_TABS;
}
