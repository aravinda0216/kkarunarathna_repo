import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { catchError, map, of, startWith } from 'rxjs';
import { PolicyApiService } from '../../core/api/policy-api.service';
import type { RejectApplicationRequest } from '../../core/models/application.models';
import type { ReasonCode } from '../../core/models/policy.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';

export interface RejectApplicationDialogData {
  readonly applicationId: string;
  readonly policyVersion: number;
}

export const MAX_REJECTION_COMMENT = 1000;

type CodesState =
  | { readonly status: 'loading' }
  | { readonly status: 'failed' }
  | { readonly status: 'ready'; readonly codes: readonly ReasonCode[] };

/** Rejection of an application: a reason code of the pinned policy plus a comment. Closes with the request, or '' when cancelled. */
@Component({
  selector: 'tl-reject-application-dialog',
  imports: [ReactiveFormsModule, MatButtonModule, MatDialogModule, MatFormFieldModule, MatInputModule, ErrorAlertComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './reject-application-dialog.component.html',
  styleUrl: './reject-application-dialog.component.scss',
})
export class RejectApplicationDialogComponent {
  private readonly dialogRef = inject<MatDialogRef<RejectApplicationDialogComponent, RejectApplicationRequest>>(MatDialogRef);
  protected readonly data = inject<RejectApplicationDialogData>(MAT_DIALOG_DATA);
  protected readonly maxComment = MAX_REJECTION_COMMENT;
  protected readonly form = new FormGroup({
    reason_code: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    comment: new FormControl('', { nonNullable: true, validators: [Validators.required, Validators.maxLength(MAX_REJECTION_COMMENT)] }),
  });

  protected readonly codesState = toSignal(
    inject(PolicyApiService)
      .getVersion(this.data.policyVersion)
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
    this.form.statusChanges.pipe(map(() => this.hasRequiredInput()), startWith(false)),
    { requireSync: true },
  );
  protected readonly canConfirm = computed(() => this.codesState().status === 'ready' && this.formValid());

  private hasRequiredInput(): boolean {
    const { reason_code, comment } = this.form.getRawValue();
    return reason_code !== '' && comment.trim() !== '' && this.form.valid;
  }

  protected submit(): void {
    if (!this.canConfirm()) {
      this.form.markAllAsTouched();
      return;
    }
    const { reason_code, comment } = this.form.getRawValue();
    this.dialogRef.close({ reason_code, comment: comment.trim() });
  }
}
