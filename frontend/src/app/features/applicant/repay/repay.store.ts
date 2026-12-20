import { Injectable, computed, inject, signal } from '@angular/core';
import { LoansApiService } from '../../../core/api/loans-api.service';
import { ApiError } from '../../../core/http/api-error';
import type {
  LoanSummary,
  RepaymentRequest,
  RepaymentResult,
  ScheduleView,
} from '../../../core/models/loan.models';

export type LoadState = 'loading' | 'ready' | 'failed';

const LOAN_PAGE_SIZE = 100;
const PAYMENT_FAILED = 'The payment could not be posted. Check your connection and try again.';

/** The loan figures a posted repayment changes, merged over the loan the applicant is viewing. */
function withPosted(loan: LoanSummary, result: RepaymentResult): LoanSummary {
  return {
    ...loan,
    outstanding_principal: result.outstanding_principal,
    outstanding_interest: result.outstanding_interest,
    dpd: result.dpd,
    bucket: result.bucket,
    state: result.loan_state,
    next_due_date: result.next_due_date,
    total_overdue: result.total_overdue,
  };
}

/** State of the applicant Repay screen: their loans, the open schedule and the last payment. */
@Injectable()
export class RepayStore {
  private readonly api = inject(LoansApiService);

  readonly loans = signal<readonly LoanSummary[]>([]);
  readonly listState = signal<LoadState>('loading');
  readonly selectedId = signal<string | null>(null);
  readonly schedule = signal<ScheduleView | null>(null);
  readonly scheduleState = signal<LoadState>('loading');
  readonly paying = signal(false);
  readonly payError = signal<string | null>(null);
  readonly result = signal<RepaymentResult | null>(null);

  readonly selected = computed(() => this.loans().find((loan) => loan.id === this.selectedId()) ?? null);

  loadLoans(): void {
    this.listState.set('loading');
    this.api.list({ status: ['ACTIVE', 'CLOSED'], limit: LOAN_PAGE_SIZE }).subscribe({
      next: (page) => {
        this.loans.set(page.items);
        this.listState.set('ready');
        const first = page.items[0];
        if (first !== undefined) {
          this.select(first.id);
        }
      },
      error: () => this.listState.set('failed'),
    });
  }

  select(loanId: string): void {
    this.selectedId.set(loanId);
    this.result.set(null);
    this.payError.set(null);
    this.fetchSchedule(loanId);
  }

  pay(request: RepaymentRequest): void {
    const loan = this.selected();
    if (loan === null || this.paying()) {
      return;
    }
    this.paying.set(true);
    this.payError.set(null);
    this.api.postRepayment(loan.id, request).subscribe({
      next: (result) => {
        this.paying.set(false);
        this.result.set(result);
        this.loans.update((all) => all.map((l) => (l.id === loan.id ? withPosted(l, result) : l)));
        this.fetchSchedule(loan.id);
      },
      error: (error: unknown) => {
        this.paying.set(false);
        this.payError.set(error instanceof ApiError ? error.message : PAYMENT_FAILED);
      },
    });
  }

  /** Loads a schedule; an answer for a loan that is no longer selected is discarded. */
  private fetchSchedule(loanId: string): void {
    this.scheduleState.set('loading');
    this.api.schedule(loanId).subscribe({
      next: (schedule) => {
        if (this.selectedId() === loanId) {
          this.schedule.set(schedule);
          this.scheduleState.set('ready');
        }
      },
      error: () => {
        if (this.selectedId() === loanId) {
          this.scheduleState.set('failed');
        }
      },
    });
  }
}
