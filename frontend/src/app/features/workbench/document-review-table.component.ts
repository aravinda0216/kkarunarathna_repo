import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import type { DocumentView } from '../../core/models/application.models';
import type { DocumentStatus } from '../../core/models/enums';
import { StatusChipComponent, type StatusTone } from '../../shared/components/status-chip.component';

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

/** Documents of one application with Verify and Reject, each enabled only while the document is Uploaded. */
@Component({
  selector: 'tl-document-review-table',
  imports: [DatePipe, MatButtonModule, StatusChipComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="table-card">
      <div class="table-scroll">
        <table>
          <caption>Documents submitted with this application</caption>
          <thead>
            <tr>
              <th scope="col">Document</th>
              <th scope="col">Status</th>
              <th scope="col">File</th>
              <th scope="col">Uploaded</th>
              <th scope="col"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            @for (document of documents(); track document.id) {
              <tr>
                <th scope="row" class="label">{{ document.label }}</th>
                <td>
                  <tl-status-chip [label]="statusLabel(document.status)" [tone]="statusTone(document.status)" />
                  @if (document.rejection_reason; as reason) {
                    <p class="reason">Reason: {{ reason }}</p>
                  }
                </td>
                <td>{{ document.filename ?? 'Not uploaded' }}</td>
                <td class="tl-num">
                  @if (document.uploaded_at; as uploadedAt) {
                    {{ uploadedAt | date: 'd MMM y' }}
                  } @else {
                    -
                  }
                </td>
                <td class="action">
                  <button
                    mat-flat-button
                    type="button"
                    [attr.aria-label]="'Verify ' + document.label"
                    [disabled]="!canReview(document)"
                    (click)="verify.emit(document)"
                  >
                    Verify
                  </button>
                  <button
                    mat-stroked-button
                    type="button"
                    [attr.aria-label]="'Reject ' + document.label"
                    [disabled]="!canReview(document)"
                    (click)="reject.emit(document)"
                  >
                    Reject
                  </button>
                </td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </div>
  `,
  styleUrl: './document-review-table.component.scss',
})
export class DocumentReviewTableComponent {
  readonly documents = input.required<readonly DocumentView[]>();
  /** True while a review request is running, so a second click cannot race the first. */
  readonly busy = input(false);
  readonly verify = output<DocumentView>();
  readonly reject = output<DocumentView>();

  protected canReview(document: DocumentView): boolean {
    return document.status === 'UPLOADED' && !this.busy();
  }

  protected statusLabel(status: DocumentStatus): string {
    return STATUS_LABELS[status];
  }

  protected statusTone(status: DocumentStatus): StatusTone {
    return STATUS_TONES[status];
  }
}
