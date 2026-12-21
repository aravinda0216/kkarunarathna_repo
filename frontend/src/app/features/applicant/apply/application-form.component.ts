import { ChangeDetectionStrategy, Component, ElementRef, Injector, type OnInit, afterNextRender, computed, inject, input, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { ApplicationsApiService } from '../../../core/api/applications-api.service';
import { ApiError, customerMessages, fieldErrors } from '../../../core/http/api-error';
import type { ApplicationDetail } from '../../../core/models/application.models';
import type { ApplicantProfileView } from '../../../core/models/auth.models';
import type { CatalogueProduct } from '../../../core/models/catalogue.models';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import {
  type ApplicationFormField,
  buildApplicationForm,
  fieldMessage,
  toRequest,
} from './application-form.model';
import { amountWarning, tenureWarning } from './range-warnings';

type SubmitProblem =
  | { kind: 'violation'; messages: readonly string[] }
  | { kind: 'error'; message: string };

const VIOLATION_FALLBACK = 'Your application cannot be accepted under the current lending policy.';

/** Application details form for one product, with its required-document checklist. */
@Component({
  selector: 'tl-application-form',
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    ErrorAlertComponent,
    InrMoneyPipe,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './application-form.component.html',
  styleUrl: './application-form.component.scss',
})
export class ApplicationFormComponent implements OnInit {
  private readonly api = inject(ApplicationsApiService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  readonly product = input.required<CatalogueProduct>();
  readonly profile = input<ApplicantProfileView | null>(null);
  readonly submitted = output<ApplicationDetail>();
  readonly back = output<void>();

  protected readonly form = buildApplicationForm();
  protected readonly submitting = signal(false);
  protected readonly problem = signal<SubmitProblem | null>(null);

  private readonly amount = toSignal(this.form.controls.amount.valueChanges, { initialValue: '' });
  private readonly tenure = toSignal(this.form.controls.tenure_months.valueChanges, { initialValue: '' });
  protected readonly amountNote = computed(() => amountWarning(this.amount(), this.product()));
  protected readonly tenureNote = computed(() => tenureWarning(this.tenure(), this.product()));

  ngOnInit(): void {
    const profile = this.profile();
    if (profile !== null) {
      this.form.patchValue({
        date_of_birth: profile.date_of_birth,
        declared_monthly_income: profile.declared_monthly_income,
      });
    }
  }

  protected message(field: ApplicationFormField): string {
    return fieldMessage(this.form, field);
  }

  protected submit(): void {
    this.problem.set(null);
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.focusAfterRender('input.ng-invalid');
      return;
    }
    this.submitting.set(true);
    this.api.submit(toRequest(this.form, this.product().product_code)).subscribe({
      next: (application) => {
        this.submitting.set(false);
        this.submitted.emit(application);
      },
      error: (error: unknown) => {
        this.submitting.set(false);
        this.fail(error);
      },
    });
  }

  private fail(error: unknown): void {
    if (error instanceof ApiError && error.code === 'POLICY_VIOLATION') {
      const messages = customerMessages(error);
      this.problem.set({ kind: 'violation', messages: messages.length > 0 ? messages : [VIOLATION_FALLBACK] });
      this.focusAfterRender('[data-violation]');
      return;
    }
    if (error instanceof ApiError && this.applyFieldErrors(error)) {
      this.focusAfterRender('input.ng-invalid');
      return;
    }
    const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
    this.problem.set({ kind: 'error', message });
  }

  /** Maps VALIDATION_ERROR field messages onto their controls; false when none matched. */
  private applyFieldErrors(error: ApiError): boolean {
    let matched = false;
    for (const { field, message } of fieldErrors(error)) {
      const control = this.form.get(field);
      if (control !== null) {
        control.setErrors({ server: message });
        control.markAsTouched();
        matched = true;
      }
    }
    return matched;
  }

  private focusAfterRender(selector: string): void {
    afterNextRender(
      () => this.host.nativeElement.querySelector<HTMLElement>(selector)?.focus(),
      { injector: this.injector },
    );
  }
}
