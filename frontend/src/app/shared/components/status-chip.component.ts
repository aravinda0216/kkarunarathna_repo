import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

export type StatusTone = 'neutral' | 'info' | 'success' | 'warning' | 'error';

const TONE_ICONS: Record<StatusTone, string> = {
  neutral: 'radio_button_unchecked',
  info: 'info',
  success: 'check_circle',
  warning: 'warning',
  error: 'cancel',
};

/** Status shown as text plus icon (never colour alone). */
@Component({
  selector: 'tl-status-chip',
  imports: [MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span class="chip" [class]="'chip tone-' + tone()">
      <mat-icon class="chip-icon" aria-hidden="true">{{ icon() }}</mat-icon>
      <span class="chip-text">{{ label() }}</span>
    </span>
  `,
  styles: `
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 10px 2px 6px;
      border-radius: 16px;
      border: 1px solid currentColor;
      font: var(--mat-sys-label-medium);
      background: var(--mat-sys-surface);
    }
    .chip-icon {
      width: 18px;
      height: 18px;
      font-size: 18px;
    }
    .tone-neutral {
      color: var(--mat-sys-on-surface-variant);
    }
    .tone-info {
      color: var(--mat-sys-primary);
    }
    .tone-success {
      color: var(--tl-success, var(--mat-sys-tertiary));
    }
    .tone-warning {
      color: var(--tl-warning, var(--mat-sys-secondary));
    }
    .tone-error {
      color: var(--mat-sys-error);
    }
  `,
})
export class StatusChipComponent {
  readonly label = input.required<string>();
  readonly tone = input<StatusTone>('neutral');
  protected readonly icon = computed(() => TONE_ICONS[this.tone()]);
}
