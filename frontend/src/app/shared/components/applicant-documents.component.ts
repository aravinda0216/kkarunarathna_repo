import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import type { DocumentView } from '../../core/models/application.models';
import type { DocumentStatus } from '../../core/models/enums';
import type { DocumentUpload } from './document-checklist.component';
import { StatusChipComponent, type StatusTone } from './status-chip.component';

const STATUS_LABELS: Record<DocumentStatus, string> = {
  PENDING: 'Pending',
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

/** Applicant document rows: status text with icon, file details, rejection reason, (re-)upload. */
@Component({
  selector: 'tl-applicant-documents',
  imports: [MatButtonModule, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (documents().length === 0) {
      <p class="empty">No documents are needed for this application.</p>
    } @else {
      <ul class="docs" aria-label="Documents">
        @for (doc of documents(); track doc.id) {
          <li class="doc" [class.rejected]="doc.status === 'REJECTED'">
            <div class="doc-main">
              <span class="doc-label">{{ doc.label }}</span>
              @if (doc.filename) {
                <span class="doc-meta">{{ doc.filename }}@if (doc.size_bytes !== null) { &middot; {{ kilobytes(doc.size_bytes) }} KB }</span>
              }
            </div>
            <div class="doc-actions">
              <tl-status-chip [label]="statusLabel(doc.status)" [tone]="statusTone(doc.status)" />
              @if (canUpload(doc)) {
                <input
                  #picker
                  class="visually-hidden"
                  type="file"
                  tabindex="-1"
                  accept="application/pdf,image/jpeg,image/png"
                  [attr.aria-label]="'Choose file for ' + doc.label"
                  (change)="pick(doc, picker)"
                />
                <button
                  mat-flat-button
                  type="button"
                  class="doc-button"
                  [class.reupload]="doc.status === 'REJECTED'"
                  [disabled]="busyId() === doc.id"
                  [attr.aria-label]="verb(doc) + ' ' + doc.label"
                  (click)="picker.click()"
                >
                  {{ busyId() === doc.id ? 'Uploading...' : verb(doc) }}
                </button>
              }
            </div>
            @if (doc.status === 'REJECTED' && doc.rejection_reason) {
              <p class="doc-reason"><strong>Why it was rejected:</strong> {{ doc.rejection_reason }}</p>
            }
          </li>
        }
      </ul>
    }
  `,
  styles: `
    :host {
      display: block;
    }
    .docs {
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .doc {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px 16px;
      padding: 12px 0;
      border-bottom: 1px solid var(--mat-sys-outline-variant);
    }
    .doc:last-child {
      border-bottom: 0;
    }
    .doc-main {
      display: flex;
      flex: 1 1 200px;
      flex-direction: column;
      min-width: 0;
    }
    .doc-label {
      color: var(--tl-ink);
      font-weight: 500;
    }
    .doc-meta {
      overflow-wrap: anywhere;
      color: var(--mat-sys-on-surface-variant);
      font-size: 0.8125rem;
      font-variant-numeric: tabular-nums;
    }
    .doc-actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .doc-reason {
      flex-basis: 100%;
      margin: 0;
      padding: 8px 12px;
      border-left: 3px solid var(--mat-sys-error);
      border-radius: 0 var(--tl-radius-sm) var(--tl-radius-sm) 0;
      background: var(--mat-sys-error-container);
      color: var(--mat-sys-on-error-container);
    }
    .doc-button {
      min-height: 40px;
    }
    .empty {
      margin: 0;
      color: var(--mat-sys-on-surface-variant);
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
export class ApplicantDocumentsComponent {
  readonly documents = input.required<readonly DocumentView[]>();
  /** Id of the document whose upload is in flight. */
  readonly busyId = input<string | null>(null);
  readonly upload = output<DocumentUpload>();

  protected statusLabel(status: DocumentStatus): string {
    return STATUS_LABELS[status];
  }

  protected statusTone(status: DocumentStatus): StatusTone {
    return STATUS_TONES[status];
  }

  protected canUpload(doc: DocumentView): boolean {
    return doc.status === 'PENDING' || doc.status === 'REJECTED';
  }

  protected verb(doc: DocumentView): string {
    return doc.status === 'REJECTED' ? 'Re-upload' : 'Upload';
  }

  protected kilobytes(bytes: number): number {
    return Math.max(1, Math.round(bytes / 1024));
  }

  protected pick(document: DocumentView, picker: HTMLInputElement): void {
    const file = picker.files?.item(0);
    if (file) {
      this.upload.emit({ document, file });
      picker.value = '';
    }
  }
}
