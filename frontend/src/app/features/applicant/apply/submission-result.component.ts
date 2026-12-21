import { ChangeDetectionStrategy, Component, ElementRef, Injector, afterNextRender, computed, inject, input, linkedSignal, output, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';
import { DocumentsApiService } from '../../../core/api/documents-api.service';
import { ApiError } from '../../../core/http/api-error';
import type { ApplicationDetail, DocumentView } from '../../../core/models/application.models';
import { ApplicantDocumentsComponent } from '../../../shared/components/applicant-documents.component';
import { DecisionPanelComponent } from '../../../shared/components/decision-panel.component';
import type { DocumentUpload } from '../../../shared/components/document-checklist.component';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { MaskAadhaarPipe } from '../../../shared/pipes/mask-aadhaar.pipe';
import { MaskPanPipe } from '../../../shared/pipes/mask-pan.pipe';
import { StateLabelPipe } from '../../../shared/pipes/state-label.pipe';
import { customerMessagesOf } from '../../../shared/util/decision-messages';
import { stateTone } from '../../../shared/util/state-tone';

/** Outcome of a submitted application: decision, masked identifiers and document uploads. */
@Component({
  selector: 'tl-submission-result',
  imports: [
    MatButtonModule,
    RouterLink,
    ApplicantDocumentsComponent,
    DecisionPanelComponent,
    ErrorAlertComponent,
    StatusChipComponent,
    InrMoneyPipe,
    MaskAadhaarPipe,
    MaskPanPipe,
    StateLabelPipe,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './submission-result.component.html',
  styleUrl: './submission-result.component.scss',
})
export class SubmissionResultComponent {
  private readonly documentsApi = inject(DocumentsApiService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  readonly application = input.required<ApplicationDetail>();
  readonly another = output<void>();

  protected readonly documents = linkedSignal<readonly DocumentView[]>(() => this.application().documents);
  protected readonly state = linkedSignal(() => this.application().state);
  protected readonly busyId = signal<string | null>(null);
  protected readonly uploadError = signal<string | null>(null);

  protected readonly tone = computed(() => stateTone(this.state()));
  protected readonly messages = computed(() => customerMessagesOf(this.application().decision));
  protected readonly uploadedCount = computed(
    () => this.documents().filter((d) => d.status === 'UPLOADED' || d.status === 'VERIFIED').length,
  );

  protected upload({ document, file }: DocumentUpload): void {
    this.busyId.set(document.id);
    this.uploadError.set(null);
    this.documentsApi.upload(this.application().id, document.id, file).subscribe({
      next: ({ application_state, ...updated }) => {
        this.busyId.set(null);
        this.state.set(application_state);
        this.documents.update((rows) => rows.map((row) => (row.id === updated.id ? updated : row)));
        this.focusNextUpload();
      },
      error: (error: unknown) => {
        this.busyId.set(null);
        this.uploadError.set(
          error instanceof ApiError ? error.message : 'The upload failed. Please try again.',
        );
      },
    });
  }

  private focusNextUpload(): void {
    afterNextRender(
      () => this.host.nativeElement.querySelector<HTMLElement>('.doc button')?.focus(),
      { injector: this.injector },
    );
  }
}
