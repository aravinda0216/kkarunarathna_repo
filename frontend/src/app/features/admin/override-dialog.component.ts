import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  type ValidationErrors,
  Validators,
} from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { catchError, map, of, startWith } from 'rxjs';
import { AdminApiService } from '../../core/api/admin-api.service';
import { PolicyApiService } from '../../core/api/policy-api.service';
import { ApiError } from '../../core/http/api-error';
import type { ApplicationSummary, OverrideResult } from '../../core/models/application.models';
import type { ReasonCode } from '../../core/models/policy.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { OUTCOME_LABELS } from './applications-format';

export interface OverrideDialogData {
  readonly application: ApplicationSummary;
}

export const MIN_COMMENT = 10;
export const MAX_COMMENT = 1000;

type CodesState =
  | { readonly status: 'loading' }
  | { readonly status: 'failed' }
  | { readonly status: 'ready'; readonly codes: readonly ReasonCode[] };

function trimmedLength(min: number): (control: AbstractControl<string>) => ValidationErrors | null {
  return (control) => (control.value.trim().length >= min ? null : { minTrimmed: { min } });
}

/** Override of an AUTO_REJECTED decision (EP-33): pinned-policy reason code plus a 10+ character comment. */
@Component({
  selector: 'tl-override-dialog',
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    ErrorAlertComponent,
    StatusChipComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './override-dialog.component.html',
  styleUrl: './override-dialog.component.scss',
})
export class OverrideDialogComponent {
  private readonly admin = inject(AdminApiService);
  private readonly dialogRef = inject<MatDialogRef<OverrideDialogComponent, OverrideResult>>(MatDialogRef);
  protected readonly application = inject<OverrideDialogData>(MAT_DIALOG_DATA).application;

  protected readonly minComment = MIN_COMMENT;
  protected readonly maxComment = MAX_COMMENT;
  protected readonly originalOutcome = OUTCOME_LABELS.AUTO_REJECT;
  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly form = new FormGroup({
    reason_code: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    comment: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, trimmedLength(MIN_COMMENT), Validators.maxLength(MAX_COMMENT)],
    }),
  });

  protected readonly codesState = toSignal(
    inject(PolicyApiService)
      .getVersion(this.application.policy_version)
      .pipe(
        map((policy): CodesState => ({ status: 'ready', codes: policy.document.reason_codes })),
        catchError(() => of<CodesState>({ status: 'failed' })),
        startWith<CodesState>({ status: 'loading' }),
      ),
    { requireSync: true },
  );
  protected readonly codes = computed(() => {
    const state = this.codesState();
    return state.status === 'ready' ? state.codes : [];
  });
  private readonly formValid = toSignal(
    this.form.statusChanges.pipe(map(() => this.form.valid), startWith(this.form.valid)),
    { requireSync: true },
  );
  protected readonly canConfirm = computed(
    () => this.codesState().status === 'ready' && this.formValid() && !this.submitting(),
  );
  private readonly commentText = toSignal(
    this.form.controls.comment.valueChanges.pipe(startWith('')),
    { requireSync: true },
  );
  protected readonly commentLength = computed(() => this.commentText().trim().length);

  protected submit(): void {
    if (!this.canConfirm()) {
      this.form.markAllAsTouched();
      return;
    }
    const { reason_code, comment } = this.form.getRawValue();
    this.submitting.set(true);
    this.errorMessage.set(null);
    this.admin.override(this.application.id, { reason_code, comment: comment.trim() }).subscribe({
      next: (result) => this.dialogRef.close(result),
      error: (error: unknown) => {
        this.submitting.set(false);
        this.errorMessage.set(
          error instanceof ApiError ? error.message : 'The override could not be recorded. Try again.',
        );
      },
    });
  }
}
