import { Injectable, computed, inject, signal } from '@angular/core';
import { ApplicationsApiService } from '../../../core/api/applications-api.service';
import { DocumentsApiService } from '../../../core/api/documents-api.service';
import { ApiError } from '../../../core/http/api-error';
import type { ApplicationDetail, ApplicationSummary } from '../../../core/models/application.models';
import type { DocumentUpload } from '../../../shared/components/document-checklist.component';

export type LoadState = 'loading' | 'ready' | 'failed';

const REUPLOAD_NOTICE = 'Document uploaded. Your application is back with our verification team.';

function messageOf(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

/** State of the applicant's Track screen: the application list, the open detail and re-uploads. */
@Injectable()
export class TrackStore {
  private readonly applicationsApi = inject(ApplicationsApiService);
  private readonly documentsApi = inject(DocumentsApiService);

  readonly items = signal<readonly ApplicationSummary[]>([]);
  readonly listState = signal<LoadState>('loading');
  readonly selectedId = signal<string | null>(null);
  readonly detail = signal<ApplicationDetail | null>(null);
  readonly detailState = signal<LoadState>('loading');
  readonly detailError = signal<string | null>(null);
  readonly busyDocumentId = signal<string | null>(null);
  readonly uploadError = signal<string | null>(null);
  readonly notice = signal<string | null>(null);
  /** Set when the applicant picked an application, so its heading takes focus once loaded. */
  readonly focusRequested = signal(false);

  readonly rejectedCount = computed(
    () => this.detail()?.documents.filter((d) => d.status === 'REJECTED').length ?? 0,
  );

  loadList(): void {
    this.listState.set('loading');
    this.applicationsApi.list({ limit: 100 }).subscribe({
      next: (page) => {
        this.items.set(page.items);
        this.listState.set('ready');
      },
      error: () => this.listState.set('failed'),
    });
  }

  /** Opens an application; answers for a previously selected one are discarded. */
  select(id: string): void {
    this.selectedId.set(id);
    this.notice.set(null);
    this.uploadError.set(null);
    this.detailState.set('loading');
    this.fetchDetail(id, () => this.detailState.set('ready'));
  }

  reupload({ document, file }: DocumentUpload): void {
    const current = this.detail();
    if (current === null) {
      return;
    }
    this.busyDocumentId.set(document.id);
    this.uploadError.set(null);
    this.notice.set(null);
    this.documentsApi.upload(current.id, document.id, file).subscribe({
      next: () => {
        this.busyDocumentId.set(null);
        this.fetchDetail(current.id, () => this.notice.set(REUPLOAD_NOTICE));
      },
      error: (error: unknown) => {
        this.busyDocumentId.set(null);
        this.uploadError.set(messageOf(error, 'The upload failed. Please try again.'));
      },
    });
  }

  private fetchDetail(id: string, onLoaded: () => void): void {
    this.applicationsApi.get(id).subscribe({
      next: (application) => {
        if (this.selectedId() !== id) {
          return;
        }
        this.detail.set(application);
        this.detailError.set(null);
        this.items.update((rows) =>
          rows.map((row) => (row.id === id ? { ...row, state: application.state } : row)),
        );
        onLoaded();
      },
      error: (error: unknown) => {
        if (this.selectedId() === id) {
          this.detail.set(null);
          this.detailError.set(messageOf(error, 'We could not load this application.'));
          this.detailState.set('failed');
        }
      },
    });
  }
}
