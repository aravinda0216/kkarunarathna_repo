import { ChangeDetectionStrategy, Component, viewChild } from '@angular/core';
import { PageHeaderComponent } from '../../shared/components/page-header.component';
import { BusinessDatePanelComponent } from './business-date-panel.component';
import { EodPanelComponent } from './eod-panel.component';
import { LoanRepaymentPanelComponent } from './loan-repayment-panel.component';

/** /operations: business date, end-of-day run and repayment posting (E9-S2). */
@Component({
  selector: 'tl-operations-home-page',
  imports: [PageHeaderComponent, BusinessDatePanelComponent, EodPanelComponent, LoanRepaymentPanelComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header
      title="Operations"
      subtitle="Business date, end-of-day and repayments. All date logic uses the business date, not the wall clock."
    />
    <div class="top">
      <tl-business-date-panel />
      <tl-eod-panel (completed)="afterEndOfDay()" />
    </div>
    <tl-loan-repayment-panel />
  `,
  styles: `
    :host {
      display: block;
    }
    .top {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
      gap: 16px;
      margin-bottom: 16px;
      align-items: start;
    }
  `,
})
export class OperationsHomePage {
  private readonly datePanel = viewChild.required(BusinessDatePanelComponent);
  private readonly repayments = viewChild.required(LoanRepaymentPanelComponent);

  /** End-of-day changes "last run" and the buckets, so both read-outs are fetched again. */
  protected afterEndOfDay(): void {
    this.datePanel().refresh();
    this.repayments().reload();
  }
}
