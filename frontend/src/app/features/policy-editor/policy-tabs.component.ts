import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

export type PolicyTab = 'products' | 'reason-codes' | 'history';

/** Section links of the Policy Editor: the editable Products and Reason codes, and the read-only History. */
@Component({
  selector: 'tl-policy-tabs',
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav class="tabs" aria-label="Policy editor sections">
      <a class="tab" routerLink="/policy" [attr.aria-current]="current() === 'products' ? 'page' : null"
        >Products</a
      >
      <a
        class="tab"
        routerLink="/policy"
        [queryParams]="{ tab: 'reason-codes' }"
        [attr.aria-current]="current() === 'reason-codes' ? 'page' : null"
        >Reason codes</a
      >
      <a
        class="tab"
        routerLink="/policy/history"
        [attr.aria-current]="current() === 'history' ? 'page' : null"
        >History</a
      >
    </nav>
  `,
  styles: `
    .tabs {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--mat-sys-outline-variant);
    }

    .tab {
      padding: 12px 20px;
      border-bottom: var(--tl-rule) solid transparent;
      color: var(--mat-sys-on-surface-variant);
      font: var(--mat-sys-label-large);
      text-decoration: none;

      &:hover {
        background: var(--tl-accent-soft);
        color: var(--tl-ink);
      }

      &[aria-current='page'] {
        border-bottom-color: var(--tl-accent);
        color: var(--tl-ink);
      }

      &:focus-visible {
        outline: 3px solid var(--tl-focus);
        outline-offset: -3px;
      }
    }
  `,
})
export class PolicyTabsComponent {
  readonly current = input.required<PolicyTab>();
}
