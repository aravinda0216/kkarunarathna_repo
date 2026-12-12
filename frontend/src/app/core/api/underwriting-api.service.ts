import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { ApplicationState } from '../models/enums';
import type {
  ApplicationPage,
  ApplicationStateResult,
  RejectApplicationRequest,
  RequestReuploadRequest,
} from '../models/application.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

export interface QueueQuery extends PageQuery {
  status?: readonly ApplicationState[];
}

@Injectable({ providedIn: 'root' })
export class UnderwritingApiService {
  private readonly http = inject(HttpClient);

  private actionUrl(applicationId: string, action: string): string {
    return apiUrl(`/applications/${encodeURIComponent(applicationId)}/${action}`);
  }

  /** GET /api/v1/underwriting/queue */
  queue(query: QueueQuery = {}): Observable<ApplicationPage> {
    return this.http.get<ApplicationPage>(apiUrl('/underwriting/queue'), {
      params: toParams({ ...query }),
    });
  }

  /** POST /api/v1/applications/{application_id}/request-reupload */
  requestReupload(
    applicationId: string,
    request: RequestReuploadRequest,
  ): Observable<ApplicationStateResult> {
    return this.http.post<ApplicationStateResult>(
      this.actionUrl(applicationId, 'request-reupload'),
      request,
    );
  }

  /** POST /api/v1/applications/{application_id}/reject */
  reject(
    applicationId: string,
    request: RejectApplicationRequest,
  ): Observable<ApplicationStateResult> {
    return this.http.post<ApplicationStateResult>(this.actionUrl(applicationId, 'reject'), request);
  }

  /** POST /api/v1/applications/{application_id}/approve */
  approve(applicationId: string): Observable<ApplicationStateResult> {
    return this.http.post<ApplicationStateResult>(this.actionUrl(applicationId, 'approve'), null);
  }
}
