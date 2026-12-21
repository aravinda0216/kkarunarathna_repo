import { ChangeDetectionStrategy, Component, OnInit, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { ApplicantMastheadComponent } from '../../../shared/components/applicant-masthead.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { BucketLabelPipe } from '../../../shared/pipes/bucket-label.pipe';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { LoanSummaryCardComponent } from './loan-summary-card.component';
import { PaymentPanelComponent } from './payment-panel.component';
import { RepayStore } from './repay.store';
import { ScheduleTableComponent } from './schedule-table.component';

/** Applicant Repay screen: their loans, the open loan's position and schedule, and payment. */
@Component({
  selector: 'tl-repay-page',
  imports: [
    MatButtonModule,
    ApplicantMastheadComponent,
    EmptyStateComponent,
    ErrorAlertComponent,
    LoanSummaryCardComponent,
    PaymentPanelComponent,
    ScheduleTableComponent,
    BucketLabelPipe,
    InrMoneyPipe,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './repay.page.html',
  styleUrl: './repay.page.scss',
})
export class RepayPage implements OnInit {
  protected readonly store = inject(RepayStore);

  ngOnInit(): void {
    this.store.loadLoans();
  }
}
