import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

/** Error region announced to assistive technology. */
@Component({
  selector: 'tl-error-alert',
  imports: [MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (message(); as text) {
      <div class="alert" role="alert">
        <mat-icon class="alert-icon" aria-hidden="true">error_outline</mat-icon>
        <div class="alert-body">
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
      </div>
    }
  `,
  styles: `
    .alert {
      display: flex;
      gap: 12px;
      align-items: flex-start;
      padding: 12px 16px;
      border-radius: 8px;
      border: 1px solid color-mix(in srgb, var(--mat-sys-error) 35%, transparent);
      border-left: 4px solid var(--mat-sys-error);
      color: var(--mat-sys-on-error-container);
      background: var(--mat-sys-error-container);
    }
    .alert-icon {
      flex: none;
      color: var(--mat-sys-error);
    }
    .alert-body {
      min-width: 0;
    }
    .alert-title {
      display: block;
      margin-bottom: 2px;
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
