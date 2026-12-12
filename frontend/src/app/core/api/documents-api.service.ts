import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { DocumentActionResult, RejectDocumentRequest } from '../models/application.models';
import { apiUrl } from './api-http';

@Injectable({ providedIn: 'root' })
export class DocumentsApiService {
  private readonly http = inject(HttpClient);

  private documentUrl(applicationId: string, documentId: string, action: string): string {
    const app = encodeURIComponent(applicationId);
    const doc = encodeURIComponent(documentId);
    return apiUrl(`/applications/${app}/documents/${doc}/${action}`);
  }

  /** POST /api/v1/applications/{application_id}/documents/{document_id}/upload (multipart) */
  upload(applicationId: string, documentId: string, file: File): Observable<DocumentActionResult> {
    const form = new FormData();
    form.append('file', file, file.name);
    return this.http.post<DocumentActionResult>(
      this.documentUrl(applicationId, documentId, 'upload'),
      form,
    );
  }

  /** POST /api/v1/applications/{application_id}/documents/{document_id}/verify */
  verify(applicationId: string, documentId: string): Observable<DocumentActionResult> {
    return this.http.post<DocumentActionResult>(
      this.documentUrl(applicationId, documentId, 'verify'),
      null,
    );
  }

  /** POST /api/v1/applications/{application_id}/documents/{document_id}/reject */
  reject(
    applicationId: string,
    documentId: string,
    request: RejectDocumentRequest,
  ): Observable<DocumentActionResult> {
    return this.http.post<DocumentActionResult>(
      this.documentUrl(applicationId, documentId, 'reject'),
      request,
    );
  }
}
