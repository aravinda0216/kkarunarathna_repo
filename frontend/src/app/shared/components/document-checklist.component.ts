import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import type { DocumentView } from '../../core/models/application.models';
import type { DocumentStatus } from '../../core/models/enums';
import { StatusChipComponent, type StatusTone } from './status-chip.component';

export interface DocumentUpload {
  document: DocumentView;
  file: File;
}

const STATUS_LABELS: Record<DocumentStatus, string> = {
  PENDING: 'Pending upload',
  UPLOADED: 'Uploaded',
  VERIFIED: 'Verified',
  REJECTED: 'Rejected',
};

const STATUS_TONES: Record<DocumentStatus, StatusTone> = {
  PENDING: 'neutral',
  UPLOADED: 'info',
  VERIFIED: 'success',
  REJECTED: 'error',
};

/** Required-document rows with status and an upload / re-upload output. */
@Component({
  selector: 'tl-document-checklist',
  imports: [MatButtonModule, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ul class="checklist" aria-label="Required documents">
      @for (doc of documents(); track doc.id) {
        <li class="row">
          <span class="row-label">{{ doc.label }}</span>
          <tl-status-chip [label]="statusLabel(doc.status)" [tone]="statusTone(doc.status)" />
          @if (doc.status === 'REJECTED' && doc.rejection_reason) {
            <span class="row-reason">{{ doc.rejection_reason }}</span>
          }
          @if (canUpload(doc)) {
            <input
              #picker
              class="visually-hidden"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              [attr.aria-label]="'Choose file for ' + doc.label"
              (change)="pick(doc, picker)"
            />
            <button mat-stroked-button type="button" (click)="picker.click()">
              {{ doc.status === 'REJECTED' ? 'Re-upload' : 'Upload' }}
            </button>
          }
        </li>
      }
    </ul>
  `,
  styles: `
    .checklist {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px 16px;
      padding: 8px 0;
      border-bottom: 1px solid var(--mat-sys-outline-variant);
    }
    .row-label {
      flex: 1 1 160px;
    }
    .row-reason {
      flex-basis: 100%;
      color: var(--mat-sys-error);
    }
    .visually-hidden {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
    }
  `,
})
export class DocumentChecklistComponent {
  readonly documents = input.required<readonly DocumentView[]>();
  readonly uploadEnabled = input(true);
  readonly upload = output<DocumentUpload>();

  protected statusLabel(status: DocumentStatus): string {
    return STATUS_LABELS[status];
  }

  protected statusTone(status: DocumentStatus): StatusTone {
    return STATUS_TONES[status];
  }

  protected canUpload(doc: DocumentView): boolean {
    return this.uploadEnabled() && (doc.status === 'PENDING' || doc.status === 'REJECTED');
  }

  protected pick(document: DocumentView, picker: HTMLInputElement): void {
    const file = picker.files?.item(0);
    if (file) {
      this.upload.emit({ document, file });
      picker.value = '';
    }
  }
}
