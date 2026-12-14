import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { ApplicationState } from '../models/enums';
import type {
  ApplicationCreateRequest,
  ApplicationDetail,
  ApplicationPage,
} from '../models/application.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

export interface ApplicationListQuery extends PageQuery {
  status?: readonly ApplicationState[];
  product?: string;
}

@Injectable({ providedIn: 'root' })
export class ApplicationsApiService {
  private readonly http = inject(HttpClient);

  /** POST /api/v1/applications */
  submit(request: ApplicationCreateRequest): Observable<ApplicationDetail> {
    return this.http.post<ApplicationDetail>(apiUrl('/applications'), request);
  }

  /** GET /api/v1/applications */
  list(query: ApplicationListQuery = {}): Observable<ApplicationPage> {
    return this.http.get<ApplicationPage>(apiUrl('/applications'), {
      params: toParams({ ...query }),
    });
  }

  /** GET /api/v1/applications/{application_id} */
  get(applicationId: string): Observable<ApplicationDetail> {
    return this.http.get<ApplicationDetail>(
      apiUrl(`/applications/${encodeURIComponent(applicationId)}`),
    );
  }
}
