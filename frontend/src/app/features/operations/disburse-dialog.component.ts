import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { LoansApiService } from '../../core/api/loans-api.service';
import { ApiError } from '../../core/http/api-error';
import type { FundingSource } from '../../core/models/enums';
import type { DisbursementResult, LoanSummary } from '../../core/models/loan.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';

export interface DisburseDialogData {
  readonly loan: LoanSummary;
  readonly businessDate: string | null;
}

/** What the dialog hands back to the page; undefined means cancelled. */
export type DisburseOutcome =
  | { readonly kind: 'done'; readonly result: DisbursementResult }
  | { readonly kind: 'conflict'; readonly message: string };

export const FUNDING_SOURCES: readonly FundingSource[] = ['NEFT-STUB', 'RTGS-STUB', 'IMPS-STUB'];

/** Single full release of an APPROVED loan (EP-31): required funding source, read-only amount. */
@Component({
  selector: 'tl-disburse-dialog',
  imports: [
    DatePipe,
    InrMoneyPipe,
    ReactiveFormsModule,
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    ErrorAlertComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './disburse-dialog.component.html',
  styleUrl: './disburse-dialog.component.scss',
})
export class DisburseDialogComponent {
  private readonly api = inject(LoansApiService);
  private readonly dialogRef = inject<MatDialogRef<DisburseDialogComponent, DisburseOutcome>>(MatDialogRef);
  protected readonly data = inject<DisburseDialogData>(MAT_DIALOG_DATA);

  protected readonly sources = FUNDING_SOURCES;
  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly form = new FormGroup({
    funding_source: new FormControl<FundingSource | ''>('', { nonNullable: true, validators: [Validators.required] }),
  });

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const fundingSource = this.form.controls.funding_source.value;
    if (fundingSource === '') {
      return;
    }
    this.submitting.set(true);
    this.errorMessage.set(null);
    this.api.disburse(this.data.loan.id, { funding_source: fundingSource }).subscribe({
      next: (result) => this.dialogRef.close({ kind: 'done', result }),
      error: (error: unknown) => this.fail(error),
    });
  }

  private fail(error: unknown): void {
    this.submitting.set(false);
    if (error instanceof ApiError && error.status === 409) {
      this.dialogRef.close({ kind: 'conflict', message: error.message });
      return;
    }
    this.errorMessage.set(error instanceof ApiError ? error.message : 'The disbursement could not be recorded. Try again.');
  }
}
