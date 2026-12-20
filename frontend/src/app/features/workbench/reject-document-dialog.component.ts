import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { startWith } from 'rxjs';

export interface RejectDocumentDialogData {
  readonly documentLabel: string;
  readonly applicationId: string;
}

export const MAX_DOCUMENT_REASON = 500;

/** Collects the reason for rejecting one document; closes with the trimmed reason, or '' when cancelled. */
@Component({
  selector: 'tl-reject-document-dialog',
  imports: [ReactiveFormsModule, MatButtonModule, MatDialogModule, MatFormFieldModule, MatInputModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form (submit)="submit($event)" novalidate>
      <p class="tl-eyebrow dialog-eyebrow">Document review</p>
      <h2 mat-dialog-title>Reject {{ data.documentLabel }}</h2>
      <mat-dialog-content>
        <p class="who">Application {{ data.applicationId }}. The applicant sees this reason and can upload a new file.</p>
        <mat-form-field appearance="outline" class="field">
          <mat-label>Reason for rejection</mat-label>
          <textarea matInput rows="3" required [formControl]="reason" [attr.maxlength]="maxLength"></textarea>
          <mat-hint>Required</mat-hint>
        </mat-form-field>
      </mat-dialog-content>
      <mat-dialog-actions align="end">
        <button mat-button type="button" mat-dialog-close>Cancel</button>
        <button mat-flat-button type="submit" [disabled]="!hasReason()">Reject document</button>
      </mat-dialog-actions>
    </form>
  `,
  styles: `
    .dialog-eyebrow {
      margin: 20px 24px 0;
    }
    .who {
      margin: 0 0 16px;
      color: var(--mat-sys-on-surface-variant);
    }
    .field {
      display: block;
      margin-top: 8px;
    }
    :host ::ng-deep h2.mat-mdc-dialog-title {
      color: var(--tl-ink);
      font: var(--tl-font-section);
    }
  `,
})
export class RejectDocumentDialogComponent {
  private readonly dialogRef = inject<MatDialogRef<RejectDocumentDialogComponent, string>>(MatDialogRef);
  protected readonly data = inject<RejectDocumentDialogData>(MAT_DIALOG_DATA);
  protected readonly maxLength = MAX_DOCUMENT_REASON;
  protected readonly reason = new FormControl('', { nonNullable: true, validators: [Validators.required] });
  private readonly typed = toSignal(this.reason.valueChanges.pipe(startWith('')), { requireSync: true });
  protected readonly hasReason = computed(() => this.typed().trim() !== '');

  protected submit(event: Event): void {
    event.preventDefault();
    if (this.hasReason()) {
      this.dialogRef.close(this.reason.value.trim());
    }
  }
}
