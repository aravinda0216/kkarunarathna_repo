import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { DecisionOutcome } from '../../core/models/enums';
import { StatusChipComponent, type StatusTone } from './status-chip.component';

const OUTCOME_LABELS: Record<DecisionOutcome, string> = {
  AUTO_APPROVE: 'Auto approved',
  AUTO_REJECT: 'Auto rejected',
  MANUAL_REVIEW: 'Manual review',
  APPROVE: 'Approved',
  REJECT: 'Rejected',
  OVERRIDE: 'Overridden',
};

const OUTCOME_TONES: Record<DecisionOutcome, StatusTone> = {
  AUTO_APPROVE: 'success',
  AUTO_REJECT: 'error',
  MANUAL_REVIEW: 'warning',
  APPROVE: 'success',
  REJECT: 'error',
  OVERRIDE: 'info',
};

/** Decision outcome with customer-facing messages (used by apply and track). */
@Component({
  selector: 'tl-decision-panel',
  imports: [StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="decision" aria-label="Decision">
      <tl-status-chip [label]="label()" [tone]="tone()" />
      @if (messages().length > 0) {
        <ul class="decision-messages">
          @for (message of messages(); track $index) {
            <li>{{ message }}</li>
          }
        </ul>
      }
      @if (reasonCodes().length > 0) {
        <p class="decision-codes">Reason codes: {{ reasonCodes().join(', ') }}</p>
      }
    </section>
  `,
  styles: `
    .decision {
      padding: 16px;
      border-radius: 12px;
      border: 1px solid var(--mat-sys-outline-variant);
    }
    .decision-messages {
      margin: 12px 0 0;
      padding-left: 20px;
    }
    .decision-codes {
      margin: 8px 0 0;
      color: var(--mat-sys-on-surface-variant);
    }
  `,
})
export class DecisionPanelComponent {
  readonly outcome = input.required<DecisionOutcome>();
  readonly messages = input<readonly string[]>([]);
  readonly reasonCodes = input<readonly string[]>([]);
  protected readonly label = computed(() => OUTCOME_LABELS[this.outcome()]);
  protected readonly tone = computed(() => OUTCOME_TONES[this.outcome()]);
}
