import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import type { LoanSummary } from '../../../core/models/loan.models';
import type { Bucket } from '../../../core/models/enums';
import { StatusChipComponent, type StatusTone } from '../../../shared/components/status-chip.component';
import { BucketLabelPipe } from '../../../shared/pipes/bucket-label.pipe';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { formatDate } from '../../../shared/util/date-format';

const BUCKET_TONES: Record<Bucket, StatusTone> = {
  CURRENT: 'success',
  DPD_30: 'warning',
  DPD_60: 'warning',
  DPD_90: 'error',
  NPA: 'error',
};

/** One loan's position: EMI, outstanding principal, next due date, total overdue and bucket. */
@Component({
  selector: 'tl-loan-summary-card',
  imports: [StatusChipComponent, BucketLabelPipe, InrMoneyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let l = loan();
    <section class="card" [attr.aria-labelledby]="'summary-' + l.id">
      <h2 class="title" [id]="'summary-' + l.id" tabindex="-1" data-focus-target>
        {{ l.product_name }} <span class="loan-id tl-num">{{ l.id }}</span>
      </h2>
      <dl class="facts">
        <div class="fact"><dt>EMI</dt><dd class="tl-num" data-field="emi">{{ l.emi | inrMoney }}</dd></div>
        <div class="fact">
          <dt>Outstanding principal</dt>
          <dd class="tl-num" data-field="outstanding_principal">{{ l.outstanding_principal | inrMoney }}</dd>
        </div>
        <div class="fact">
          <dt>Next due date</dt>
          <dd class="tl-num" data-field="next_due_date">{{ nextDue() }}</dd>
        </div>
        <div class="fact">
          <dt>Total overdue</dt>
          <dd class="tl-num" data-field="total_overdue">{{ l.total_overdue | inrMoney }}</dd>
        </div>
        <div class="fact">
          <dt>Bucket</dt>
          <dd data-field="bucket"><tl-status-chip [label]="l.bucket | bucketLabel" [tone]="tone()" /></dd>
        </div>
        <div class="fact">
          <dt>Approved amount</dt>
          <dd class="tl-num" data-field="approved_amount">{{ l.approved_amount | inrMoney }}</dd>
        </div>
      </dl>
      <p class="terms tl-num">{{ l.annual_rate }}% a year over {{ l.tenure_months }} months</p>
    </section>
  `,
  styleUrl: './loan-summary-card.component.scss',
})
export class LoanSummaryCardComponent {
  readonly loan = input.required<LoanSummary>();

  protected tone(): StatusTone {
    return BUCKET_TONES[this.loan().bucket];
  }

  protected nextDue(): string {
    return formatDate(this.loan().next_due_date) || 'None';
  }
}
