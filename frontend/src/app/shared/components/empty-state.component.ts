import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

/** Placeholder shown when a list or section has nothing to display. */
@Component({
  selector: 'tl-empty-state',
  imports: [MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="empty">
      <mat-icon class="empty-icon" aria-hidden="true">{{ icon() }}</mat-icon>
      <h2 class="empty-title">{{ title() }}</h2>
      @if (message(); as text) {
        <p class="empty-message">{{ text }}</p>
      }
      <ng-content />
    </section>
  `,
  styles: `
    .empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 40px 16px;
      border: 1px dashed var(--mat-sys-outline-variant);
      border-radius: var(--tl-radius-md);
      background: var(--mat-sys-surface);
      text-align: center;
      color: var(--mat-sys-on-surface-variant);
    }
    .empty-icon {
      box-sizing: content-box;
      width: 32px;
      height: 32px;
      padding: 16px;
      border-radius: 50%;
      background: var(--tl-accent-soft);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tl-accent) 20%, transparent);
      color: var(--tl-accent);
      font-size: 32px;
    }
    .empty-title {
      margin: 16px 0 0;
      color: var(--tl-ink);
      font: var(--tl-font-section);
    }
    .empty-message {
      margin: 4px 0 0;
    }
  `,
})
export class EmptyStateComponent {
  readonly title = input.required<string>();
  readonly message = input<string | null>(null);
  readonly icon = input('inbox');
}
