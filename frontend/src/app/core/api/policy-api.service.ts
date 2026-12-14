import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type {
  PolicyEditorMetadata,
  PolicyPublishRequest,
  PolicyValidateRequest,
  PolicyValidationResult,
  PolicyVersionDetail,
  PolicyVersionPage,
  PolicyVersionSummary,
} from '../models/policy.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

@Injectable({ providedIn: 'root' })
export class PolicyApiService {
  private readonly http = inject(HttpClient);

  /** GET /api/v1/policies */
  list(query: PageQuery = {}): Observable<PolicyVersionPage> {
    return this.http.get<PolicyVersionPage>(apiUrl('/policies'), { params: toParams({ ...query }) });
  }

  /** POST /api/v1/policies */
  publish(request: PolicyPublishRequest): Observable<PolicyVersionSummary> {
    return this.http.post<PolicyVersionSummary>(apiUrl('/policies'), request);
  }

  /** GET /api/v1/policies/active */
  getActive(): Observable<PolicyVersionDetail> {
    return this.http.get<PolicyVersionDetail>(apiUrl('/policies/active'));
  }

  /** POST /api/v1/policies/validate */
  validate(request: PolicyValidateRequest): Observable<PolicyValidationResult> {
    return this.http.post<PolicyValidationResult>(apiUrl('/policies/validate'), request);
  }

  /** GET /api/v1/policies/editor-metadata (EP-36, AMD-001) */
  getEditorMetadata(): Observable<PolicyEditorMetadata> {
    return this.http.get<PolicyEditorMetadata>(apiUrl('/policies/editor-metadata'));
  }

  /** GET /api/v1/policies/{version} */
  getVersion(version: number): Observable<PolicyVersionDetail> {
    return this.http.get<PolicyVersionDetail>(apiUrl(`/policies/${version}`));
  }
}
