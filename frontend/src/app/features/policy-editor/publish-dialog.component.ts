import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule, type ValidatorFn, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

export interface PublishDialogData {
  /** Version the publish will create. */
  nextVersion: number;
}

const NOTE_MAX = 500;

/** A note of only whitespace counts as empty. */
const filledNote: ValidatorFn = (control) =>
  String(control.value ?? '').trim() === '' ? { required: true } : null;

/**
 * Confirmation dialog of a publish (E4-S4): asks for the change note (1..500 characters after
 * trimming) and closes with it; closes with undefined when cancelled.
 */
@Component({
  selector: 'tl-publish-dialog',
  imports: [ReactiveFormsModule, MatButtonModule, MatDialogModule, MatFormFieldModule, MatInputModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form novalidate (submit)="submit($event)">
      <h2 mat-dialog-title>Publish new policy version</h2>
      <mat-dialog-content>
        <p class="description">
          This creates version <strong class="tl-num">{{ data.nextVersion }}</strong> and makes it
          active for new applications. In-flight applications keep their pinned version. Published
          versions cannot be edited.
        </p>
        <mat-form-field appearance="outline" subscriptSizing="dynamic" class="note">
          <mat-label>Change note (required)</mat-label>
          <textarea
            matInput
            rows="3"
            cdkFocusInitial
            autocomplete="off"
            [formControl]="note"
          ></textarea>
          @if (note.invalid && note.touched) {
            <mat-error>{{ message() }}</mat-error>
          } @else {
            <mat-hint>Shown in version history and the audit log. Leave out personal identifiers.</mat-hint>
          }
        </mat-form-field>
      </mat-dialog-content>
      <mat-dialog-actions align="end">
        <button mat-button type="button" class="cancel" (click)="cancel()">Cancel</button>
        <button mat-flat-button type="submit" [disabled]="note.invalid">Publish</button>
      </mat-dialog-actions>
    </form>
  `,
  styles: `
    .description {
      margin: 0 0 16px;
      color: var(--mat-sys-on-surface-variant);

      strong {
        color: var(--tl-ink);
      }
    }

    .note {
      width: 100%;
    }
  `,
})
export class PublishDialogComponent {
  protected readonly data = inject<PublishDialogData>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject<MatDialogRef<PublishDialogComponent, string | undefined>>(MatDialogRef);
  protected readonly note = new FormControl('', {
    nonNullable: true,
    validators: [filledNote, Validators.maxLength(NOTE_MAX)],
  });

  protected message(): string {
    return this.note.hasError('maxlength')
      ? `Use at most ${NOTE_MAX} characters`
      : 'A change note is required';
  }

  protected cancel(): void {
    this.dialogRef.close();
  }

  protected submit(event: Event): void {
    event.preventDefault();
    if (this.note.invalid) {
      this.note.markAsTouched();
      return;
    }
    this.dialogRef.close(this.note.value.trim());
  }
}
