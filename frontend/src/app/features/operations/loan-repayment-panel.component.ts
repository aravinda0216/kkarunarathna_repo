import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { ErrorStateMatcher } from '@angular/material/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { LoansApiService } from '../../core/api/loans-api.service';
import { ApiError } from '../../core/http/api-error';
import type { Bucket } from '../../core/models/enums';
import type { LoanSummary, RepaymentResult } from '../../core/models/loan.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { BucketLabelPipe } from '../../shared/pipes/bucket-label.pipe';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { formatDate } from '../../shared/util/date-format';
import { normalizeDecimal } from '../../shared/util/decimal-string';
import { bucketTone } from './bucket-tone';
import {
  ImmediateErrorStateMatcher,
  repaymentAmountError,
  repaymentAmountValidator,
} from './operations-validators';

type ListState = 'loading' | 'ready' | 'failed';

/** What the operator just posted, plus the bucket the loan was in before it. */
interface PostedRepayment {
  readonly result: RepaymentResult;
  readonly previousBucket: Bucket;
}

const PAGE_SIZE = 50;

/** Search ACTIVE loans (EP-25) and post a repayment against one (EP-29). */
@Component({
  selector: 'tl-loan-repayment-panel',
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    BucketLabelPipe,
    ErrorAlertComponent,
    InrMoneyPipe,
    StatusChipComponent,
  ],
  providers: [{ provide: ErrorStateMatcher, useClass: ImmediateErrorStateMatcher }],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './loan-repayment-panel.component.html',
  styleUrl: './loan-repayment-panel.component.scss',
})
export class LoanRepaymentPanelComponent {
  private readonly api = inject(LoansApiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly listState = signal<ListState>('loading');
  protected readonly loans = signal<readonly LoanSummary[]>([]);
  protected readonly searched = signal('');
  protected readonly selected = signal<LoanSummary | null>(null);
  protected readonly posting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly posted = signal<PostedRepayment | null>(null);
  protected readonly formatDate = formatDate;
  protected readonly bucketTone = bucketTone;
  protected readonly query = new FormControl('', { nonNullable: true });
  protected readonly amount = new FormControl('', { nonNullable: true, validators: [repaymentAmountValidator] });

  constructor() {
    this.reload();
  }

  /** Fetches ACTIVE loans again for the text last searched (e.g. after end-of-day moved buckets). */
  reload(): void {
    const text = this.searched();
    this.listState.set('loading');
    this.api
      .list({ status: ['ACTIVE'], q: text === '' ? undefined : text, limit: PAGE_SIZE, offset: 0 })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.loans.set(page.items);
          this.keepSelectionIn(page.items);
          this.listState.set('ready');
        },
        error: () => this.listState.set('failed'),
      });
  }

  protected search(): void {
    this.searched.set(this.query.value.trim());
    this.reload();
  }

  protected select(loan: LoanSummary): void {
    this.selected.set(loan);
    this.posted.set(null);
    this.errorMessage.set(null);
    this.amount.reset('');
  }

  protected amountError(): string | null {
    return repaymentAmountError(this.amount);
  }

  protected post(): void {
    const loan = this.selected();
    const amount = normalizeDecimal(this.amount.value);
    if (loan === null || amount === null || this.amount.invalid) {
      this.amount.markAsTouched();
      return;
    }
    this.posting.set(true);
    this.errorMessage.set(null);
    this.api.postRepayment(loan.id, { amount }).subscribe({
      next: (result) => this.onPosted(loan, result),
      error: (error: unknown) => {
        this.posting.set(false);
        this.errorMessage.set(error instanceof ApiError ? error.message : 'The repayment could not be posted. Try again.');
      },
    });
  }

  private onPosted(loan: LoanSummary, result: RepaymentResult): void {
    this.posting.set(false);
    this.posted.set({ result, previousBucket: loan.bucket });
    this.amount.reset('');
    const updated: LoanSummary = {
      ...loan,
      outstanding_principal: result.outstanding_principal,
      outstanding_interest: result.outstanding_interest,
      dpd: result.dpd,
      bucket: result.bucket,
      state: result.loan_state,
      next_due_date: result.next_due_date,
      total_overdue: result.total_overdue,
    };
    const stillActive = result.loan_state === 'ACTIVE';
    this.loans.update((items) =>
      stillActive ? items.map((item) => (item.id === loan.id ? updated : item)) : items.filter((item) => item.id !== loan.id),
    );
    this.selected.set(stillActive ? updated : null);
  }

  private keepSelectionIn(items: readonly LoanSummary[]): void {
    const current = this.selected();
    this.selected.set(current === null ? null : (items.find((item) => item.id === current.id) ?? null));
  }
}
