import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { LoansApiService } from '../../core/api/loans-api.service';
import type { LoanSummary } from '../../core/models/loan.models';
import { BusinessDateStore } from '../../core/state/business-date.store';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import {
  DisburseDialogComponent,
  type DisburseDialogData,
  type DisburseOutcome,
} from './disburse-dialog.component';

type LoadState = 'loading' | 'ready' | 'failed';

const PAGE_SIZE = 50;
const LOAD_FAILED = 'The list of approved loans could not be loaded. Check that the backend is running and try again.';

/** /operations/disbursements: APPROVED loans awaiting a stub release (E9-S1, EP-30/EP-31). */
@Component({
  selector: 'tl-disbursements-page',
  imports: [
    DatePipe,
    InrMoneyPipe,
    MatButtonModule,
    MatIconModule,
    EmptyStateComponent,
    ErrorAlertComponent,
    PageHeaderComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './disbursements.page.html',
  styleUrl: './disbursements.page.scss',
})
export class DisbursementsPage {
  private readonly api = inject(LoansApiService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly destroyRef = inject(DestroyRef);
  private readonly businessDate = inject(BusinessDateStore);

  protected readonly loadState = signal<LoadState>('loading');
  protected readonly loans = signal<readonly LoanSummary[]>([]);
  protected readonly total = signal(0);
  protected readonly notice = signal<string | null>(null);
  protected readonly loadFailedMessage = LOAD_FAILED;

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loadState.set('loading');
    this.api
      .listPendingDisbursements({ limit: PAGE_SIZE, offset: 0 })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.loans.set(page.items);
          this.total.set(page.total);
          this.loadState.set('ready');
        },
        error: () => this.loadState.set('failed'),
      });
  }

  protected disburse(loan: LoanSummary): void {
    const data: DisburseDialogData = { loan, businessDate: this.businessDate.businessDate() };
    this.dialog
      .open<DisburseDialogComponent, DisburseDialogData, DisburseOutcome>(DisburseDialogComponent, {
        data,
        width: '480px',
        autoFocus: 'select',
      })
      .afterClosed()
      .subscribe((outcome) => this.onClosed(loan, outcome));
  }

  private onClosed(loan: LoanSummary, outcome: DisburseOutcome | '' | undefined): void {
    // A bare mat-dialog-close (the Cancel button) closes with '' rather than undefined.
    if (outcome === undefined || outcome === '') {
      return;
    }
    if (outcome.kind === 'conflict') {
      this.notice.set(`Could not disburse ${loan.id}: ${outcome.message}. The list has been refreshed.`);
      this.load();
      return;
    }
    this.notice.set(null);
    this.loans.update((items) => items.filter((item) => item.id !== loan.id));
    this.total.update((count) => Math.max(0, count - 1));
    const reference = outcome.result.disbursement.reference;
    this.snackBar.open(`Disbursed ${loan.id}. Reference ${reference}`, 'Dismiss', { duration: 8000 });
  }
}
