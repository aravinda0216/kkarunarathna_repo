import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  Injector,
  afterNextRender,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import { FormControl, ReactiveFormsModule, type AbstractControl, type ValidationErrors } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import type { LoanSummary, RepaymentRequest, RepaymentResult } from '../../../core/models/loan.models';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { BucketLabelPipe } from '../../../shared/pipes/bucket-label.pipe';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { repaymentAmountError, toRepaymentPayload } from './repay-amount';

function amountValidator(control: AbstractControl): ValidationErrors | null {
  const message = repaymentAmountError(String(control.value));
  return message === null ? null : { amount: message };
}

/** Payment form for the open loan, and the allocation of the payment just posted. */
@Component({
  selector: 'tl-payment-panel',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule, ErrorAlertComponent, InrMoneyPipe, BucketLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './payment-panel.component.html',
  styleUrl: './payment-panel.component.scss',
})
export class PaymentPanelComponent {
  readonly loan = input.required<LoanSummary>();
  readonly busy = input(false);
  readonly error = input<string | null>(null);
  readonly result = input<RepaymentResult | null>(null);
  readonly submitted = output<RepaymentRequest>();

  protected readonly amount = new FormControl('', { nonNullable: true, validators: [amountValidator] });
  private readonly allocation = viewChild<ElementRef<HTMLElement>>('allocation');
  private readonly injector = inject(Injector);

  constructor() {
    effect(() => {
      if (this.result() !== null) {
        this.amount.reset('');
        afterNextRender(() => this.allocation()?.nativeElement.focus(), { injector: this.injector });
      }
    });
  }

  protected amountMessage(): string {
    const errors = this.amount.errors;
    return typeof errors?.['amount'] === 'string' ? errors['amount'] : '';
  }

  protected onSubmit(event: Event): void {
    event.preventDefault();
    this.amount.markAsTouched();
    const payload = toRepaymentPayload(this.amount.value);
    if (payload !== null) {
      this.submitted.emit(payload);
    }
  }
}
