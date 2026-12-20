import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { ErrorStateMatcher } from '@angular/material/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { BusinessDateApiService } from '../../core/api/business-date-api.service';
import { ApiError } from '../../core/http/api-error';
import type { BusinessDateView } from '../../core/models/auth.models';
import { BusinessDateStore } from '../../core/state/business-date.store';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { formatDate, formatDateTime } from '../../shared/util/date-format';
import {
  advanceDaysError,
  advanceDaysValidator,
  ImmediateErrorStateMatcher,
  MAX_ADVANCE_DAYS,
  MIN_ADVANCE_DAYS,
} from './operations-validators';

/** Current business date, last end-of-day run and the "Advance by days" form (EP-06, EP-07). */
@Component({
  selector: 'tl-business-date-panel',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule, ErrorAlertComponent],
  providers: [{ provide: ErrorStateMatcher, useClass: ImmediateErrorStateMatcher }],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './business-date-panel.component.html',
  styleUrl: './business-date-panel.component.scss',
})
export class BusinessDatePanelComponent {
  private readonly api = inject(BusinessDateApiService);
  private readonly toolbarDate = inject(BusinessDateStore);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly view = signal<BusinessDateView | null>(null);
  protected readonly loadFailed = signal(false);
  protected readonly advancing = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly announcement = signal('');
  protected readonly formatDate = formatDate;
  protected readonly formatDateTime = formatDateTime;
  protected readonly bounds = { min: MIN_ADVANCE_DAYS, max: MAX_ADVANCE_DAYS };
  protected readonly days = new FormControl<number | null>(null, { validators: [advanceDaysValidator] });

  constructor() {
    this.refresh();
  }

  /** Re-reads the dates, e.g. after an end-of-day run changed "last run". */
  refresh(): void {
    this.api
      .get()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (view) => {
          this.view.set(view);
          this.loadFailed.set(false);
        },
        error: () => this.loadFailed.set(true),
      });
  }

  protected daysError(): string | null {
    return advanceDaysError(this.days);
  }

  protected advance(): void {
    const days = this.days.value;
    if (this.days.invalid || days === null) {
      this.days.markAsTouched();
      return;
    }
    this.advancing.set(true);
    this.errorMessage.set(null);
    this.api.advance({ days }).subscribe({
      next: (view) => {
        this.view.set(view);
        this.advancing.set(false);
        this.toolbarDate.load();
        this.announcement.set(`Business date advanced to ${formatDate(view.business_date)}. Run end-of-day to update buckets.`);
      },
      error: (error: unknown) => {
        this.advancing.set(false);
        this.errorMessage.set(error instanceof ApiError ? error.message : 'The business date could not be advanced. Try again.');
      },
    });
  }
}
