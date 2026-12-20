import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import type { PaymentStatus } from '../../../core/models/enums';
import type { InstalmentView } from '../../../core/models/loan.models';
import { StatusChipComponent, type StatusTone } from '../../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { formatDate } from '../../../shared/util/date-format';

const STATUS_LABELS: Record<PaymentStatus, string> = {
  PAID: 'Paid',
  PARTIALLY_PAID: 'Partly paid',
  UNPAID: 'Unpaid',
};

const STATUS_TONES: Record<PaymentStatus, StatusTone> = {
  PAID: 'success',
  PARTIALLY_PAID: 'warning',
  UNPAID: 'neutral',
};

/** The repayment schedule; the table scrolls inside its own region so the page never does. */
@Component({
  selector: 'tl-schedule-table',
  imports: [StatusChipComponent, InrMoneyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="sched-scroll" role="region" aria-label="Repayment schedule table" tabindex="0">
      <table>
        <caption class="sr-only">
          Instalments with due date, EMI, principal, interest, closing balance and payment status
        </caption>
        <thead>
          <tr>
            <th scope="col" class="num">No.</th>
            <th scope="col">Due date</th>
            <th scope="col" class="num">EMI</th>
            <th scope="col" class="num">Principal</th>
            <th scope="col" class="num">Interest</th>
            <th scope="col" class="num">Closing balance</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          @for (row of instalments(); track row.instalment_no) {
            <tr [class.overdue]="row.overdue">
              <td class="num tl-num">{{ row.instalment_no }}</td>
              <td class="tl-num">{{ date(row.due_date) }}</td>
              <td class="num tl-num">{{ row.emi | inrMoney }}</td>
              <td class="num tl-num">{{ row.principal | inrMoney }}</td>
              <td class="num tl-num">{{ row.interest | inrMoney }}</td>
              <td class="num tl-num">{{ row.closing_balance | inrMoney }}</td>
              <td class="status">
                <tl-status-chip [label]="label(row)" [tone]="tone(row)" />
                @if (row.overdue) {
                  <tl-status-chip label="Overdue" tone="error" />
                }
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>
  `,
  styleUrl: './schedule-table.component.scss',
})
export class ScheduleTableComponent {
  readonly instalments = input.required<readonly InstalmentView[]>();

  protected readonly date = formatDate;

  protected label(row: InstalmentView): string {
    return STATUS_LABELS[row.payment_status];
  }

  protected tone(row: InstalmentView): StatusTone {
    return STATUS_TONES[row.payment_status];
  }
}
