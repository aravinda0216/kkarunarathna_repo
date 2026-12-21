import { ChangeDetectionStrategy, Component, effect, input, output } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import {
  decimalString,
  greaterThanZero,
  maxDecimalPlaces,
  moneyWithinRange,
} from '../validators/money.validators';
import { normalizeDecimal } from '../util/decimal-string';

/** Repayment amount entry; emits the validated amount as a 2 dp decimal string. */
@Component({
  selector: 'tl-repayment-form',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form class="form" (submit)="onSubmit($event)" novalidate>
      <mat-form-field appearance="outline">
        <mat-label>Amount (INR)</mat-label>
        <input matInput inputmode="decimal" autocomplete="off" [formControl]="amount" />
        @if (amount.hasError('required')) {
          <mat-error>Enter an amount</mat-error>
        } @else if (amount.hasError('decimal') || amount.hasError('decimalPlaces')) {
          <mat-error>Use digits with at most 2 decimal places</mat-error>
        } @else if (amount.hasError('positive')) {
          <mat-error>Amount must be greater than 0</mat-error>
        } @else if (amount.hasError('range')) {
          <mat-error>Amount exceeds the payable balance</mat-error>
        }
      </mat-form-field>
      <button mat-flat-button type="submit" [disabled]="busy()">{{ submitLabel() }}</button>
    </form>
  `,
  styles: `
    .form {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      gap: 12px;
    }
  `,
})
export class RepaymentFormComponent {
  /** Upper bound (payoff amount) as a decimal string. */
  readonly maxAmount = input<string | null>(null);
  readonly busy = input(false);
  readonly submitLabel = input('Pay');
  readonly submitted = output<string>();

  readonly amount = new FormControl('', {
    nonNullable: true,
    validators: [
      Validators.required,
      decimalString(),
      maxDecimalPlaces(2),
      greaterThanZero(),
      (control) => moneyWithinRange(null, this.maxAmount())(control),
    ],
  });

  constructor() {
    // The max validator reads a signal the form cannot see: re-validate when the payoff changes.
    effect(() => {
      this.maxAmount();
      this.amount.updateValueAndValidity();
    });
  }

  protected onSubmit(event: Event): void {
    event.preventDefault();
    this.amount.markAsTouched();
    const normalised = normalizeDecimal(this.amount.value);
    if (this.amount.valid && normalised !== null) {
      this.submitted.emit(normalised);
    }
  }
}
