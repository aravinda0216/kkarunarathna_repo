import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Error region announced to assistive technology. */
@Component({
  selector: 'tl-error-alert',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (message(); as text) {
      <div class="alert" role="alert">
        <strong class="alert-title">{{ title() }}</strong>
        <span class="alert-message">{{ text }}</span>
        @if (details().length > 0) {
          <ul class="alert-details">
            @for (detail of details(); track $index) {
              <li>{{ detail }}</li>
            }
          </ul>
        }
      </div>
    }
  `,
  styles: `
    .alert {
      padding: 12px 16px;
      border-radius: 8px;
      border: 1px solid var(--mat-sys-error);
      color: var(--mat-sys-on-error-container);
      background: var(--mat-sys-error-container);
    }
    .alert-title {
      margin-right: 8px;
    }
    .alert-details {
      margin: 8px 0 0;
      padding-left: 20px;
    }
  `,
})
export class ErrorAlertComponent {
  readonly message = input<string | null>(null);
  readonly title = input('Error');
  readonly details = input<readonly string[]>([]);
}
