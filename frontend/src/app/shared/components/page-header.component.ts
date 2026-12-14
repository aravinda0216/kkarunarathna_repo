import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Page title block with an optional subtitle and projected actions. */
@Component({
  selector: 'tl-page-header',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="page-header">
      <div class="page-header-text">
        <h1 class="page-title">{{ title() }}</h1>
        @if (subtitle(); as text) {
          <p class="page-subtitle">{{ text }}</p>
        }
      </div>
      <div class="page-actions"><ng-content /></div>
    </header>
  `,
  styles: `
    .page-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
    }
    .page-title {
      margin: 0;
      color: var(--tl-ink);
      font: var(--tl-font-title);
      letter-spacing: var(--tl-tracking-tight);
    }
    .page-title::after {
      content: '';
      display: block;
      width: 40px;
      height: var(--tl-rule);
      margin-top: 8px;
      border-radius: 2px;
      background: var(--tl-accent);
    }
    .page-subtitle {
      margin: 4px 0 0;
      color: var(--mat-sys-on-surface-variant);
    }
    .page-actions {
      display: flex;
      gap: 8px;
    }
  `,
})
export class PageHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string | null>(null);
}
