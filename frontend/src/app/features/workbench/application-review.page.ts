import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ActivatedRoute, RouterLink } from '@angular/router';
import type { Observable } from 'rxjs';
import { ApplicationsApiService } from '../../core/api/applications-api.service';
import { DocumentsApiService } from '../../core/api/documents-api.service';
import { UnderwritingApiService } from '../../core/api/underwriting-api.service';
import { ApiError } from '../../core/http/api-error';
import type {
  ApplicationDetail,
  DocumentView,
  RejectApplicationRequest,
} from '../../core/models/application.models';
import type { ApplicationState } from '../../core/models/enums';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { MaskAadhaarPipe } from '../../shared/pipes/mask-aadhaar.pipe';
import { MaskPanPipe } from '../../shared/pipes/mask-pan.pipe';
import { StateLabelPipe } from '../../shared/pipes/state-label.pipe';
import { stateTone } from '../../shared/util/state-tone';
import { DocumentReviewTableComponent } from './document-review-table.component';
import {
  RejectApplicationDialogComponent,
  type RejectApplicationDialogData,
} from './reject-application-dialog.component';
import {
  RejectDocumentDialogComponent,
  type RejectDocumentDialogData,
} from './reject-document-dialog.component';

type LoadState = 'loading' | 'ready' | 'failed';

const LOAD_FAILED = 'This application could not be loaded. It may not exist, or the backend may be unreachable.';
const ACTION_FAILED = 'The action could not be completed. Try again.';
const SNACKBAR_MS = 8000;
/** States in which no underwriter decision applies: already decided, or waiting on the applicant. */
const DECISION_CLOSED_STATES: ReadonlySet<ApplicationState> = new Set<ApplicationState>([
  'DOCS_PENDING', 'APPROVED', 'REJECTED', 'AUTO_REJECTED', 'DISBURSED', 'ACTIVE', 'CLOSED',
]);

/** /workbench/:id: score, bureau flags, reason codes, documents and the underwriter decisions (E7-S5). */
@Component({
  selector: 'tl-application-review-page',
  imports: [
    DatePipe,
    InrMoneyPipe,
    MaskAadhaarPipe,
    MaskPanPipe,
    StateLabelPipe,
    MatButtonModule,
    MatIconModule,
    RouterLink,
    DocumentReviewTableComponent,
    ErrorAlertComponent,
    PageHeaderComponent,
    StatusChipComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './application-review.page.html',
  styleUrl: './application-review.page.scss',
})
export class ApplicationReviewPage {
  private readonly applications = inject(ApplicationsApiService);
  private readonly documentsApi = inject(DocumentsApiService);
  private readonly underwriting = inject(UnderwritingApiService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly destroyRef = inject(DestroyRef);
  private readonly applicationId = inject(ActivatedRoute).snapshot.paramMap.get('id') ?? '';

  protected readonly loadFailedMessage = LOAD_FAILED;
  protected readonly stateTone = stateTone;
  protected readonly loadState = signal<LoadState>('loading');
  protected readonly application = signal<ApplicationDetail | null>(null);
  protected readonly busy = signal(false);
  protected readonly actionError = signal<string | null>(null);

  protected readonly isDecisionOpen = computed(() => {
    const state = this.application()?.state;
    return state !== undefined && !DECISION_CLOSED_STATES.has(state);
  });
  protected readonly canApprove = computed(() => {
    const documents = this.application()?.documents ?? [];
    return this.isDecisionOpen() && documents.length > 0 && documents.every((d) => d.status === 'VERIFIED');
  });
  protected readonly canRequestReupload = computed(
    () => this.isDecisionOpen() && (this.application()?.documents ?? []).some((d) => d.status === 'REJECTED'),
  );

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loadState.set('loading');
    this.fetch(() => this.loadState.set('failed'));
  }

  private fetch(onError: () => void): void {
    this.applications
      .get(this.applicationId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (detail) => {
          this.application.set(detail);
          this.loadState.set('ready');
        },
        error: onError,
      });
  }

  protected verify(document: DocumentView): void {
    this.perform(this.documentsApi.verify(this.applicationId, document.id), () => this.refresh());
  }

  protected rejectDocument(document: DocumentView): void {
    const data: RejectDocumentDialogData = { documentLabel: document.label, applicationId: this.applicationId };
    this.dialog
      .open<RejectDocumentDialogComponent, RejectDocumentDialogData, string>(RejectDocumentDialogComponent, {
        data,
        width: '480px',
        autoFocus: 'textarea',
      })
      .afterClosed()
      .subscribe((reason) => {
        // A bare mat-dialog-close (Cancel) closes with '' rather than undefined.
        if (reason !== undefined && reason !== '') {
          this.perform(this.documentsApi.reject(this.applicationId, document.id, { reason }), () => this.refresh());
        }
      });
  }

  protected approve(): void {
    this.perform(this.underwriting.approve(this.applicationId), (result) =>
      this.finish(`Approved ${this.applicationId}. Loan ${result.loan_id ?? ''} is awaiting disbursement.`),
    );
  }

  protected requestReupload(): void {
    this.perform(this.underwriting.requestReupload(this.applicationId, {}), () =>
      this.finish(`Re-upload requested for ${this.applicationId}.`),
    );
  }

  protected rejectApplication(application: ApplicationDetail): void {
    const data: RejectApplicationDialogData = { applicationId: application.id, policyVersion: application.policy_version };
    this.dialog
      .open<RejectApplicationDialogComponent, RejectApplicationDialogData, RejectApplicationRequest | ''>(
        RejectApplicationDialogComponent,
        { data, width: '520px', autoFocus: 'select' },
      )
      .afterClosed()
      .subscribe((request) => {
        if (request !== undefined && request !== '') {
          this.perform(this.underwriting.reject(this.applicationId, request), () =>
            this.finish(`Rejected ${this.applicationId}.`),
          );
        }
      });
  }

  private refresh(): void {
    this.fetch(() => this.actionError.set(LOAD_FAILED));
  }

  private perform<T>(request: Observable<T>, onDone: (result: T) => void): void {
    this.busy.set(true);
    this.actionError.set(null);
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (result) => {
        this.busy.set(false);
        onDone(result);
      },
      error: (error: unknown) => {
        this.busy.set(false);
        this.actionError.set(error instanceof ApiError ? error.message : ACTION_FAILED);
      },
    });
  }

  private finish(message: string): void {
    this.snackBar.open(message, 'Dismiss', { duration: SNACKBAR_MS });
    this.refresh();
  }
}
