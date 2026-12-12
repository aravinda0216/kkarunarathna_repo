import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { AuditAction, ApplicationState } from '../models/enums';
import type { AuditEntryPage } from '../models/admin.models';
import type {
  ApplicationPage,
  OverrideRequest,
  OverrideResult,
} from '../models/application.models';
import type { PortfolioView } from '../models/operations.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

export interface AdminApplicationQuery extends PageQuery {
  status?: readonly ApplicationState[];
  product?: string;
}

export interface AuditLogQuery extends PageQuery {
  action?: AuditAction;
  entity?: string;
  entity_id?: string;
  actor_id?: string;
  from_date?: string;
  to_date?: string;
}

@Injectable({ providedIn: 'root' })
export class AdminApiService {
  private readonly http = inject(HttpClient);

  /** GET /api/v1/admin/applications */
  listApplications(query: AdminApplicationQuery = {}): Observable<ApplicationPage> {
    return this.http.get<ApplicationPage>(apiUrl('/admin/applications'), {
      params: toParams({ ...query }),
    });
  }

  /** POST /api/v1/admin/applications/{application_id}/override */
  override(applicationId: string, request: OverrideRequest): Observable<OverrideResult> {
    return this.http.post<OverrideResult>(
      apiUrl(`/admin/applications/${encodeURIComponent(applicationId)}/override`),
      request,
    );
  }

  /** GET /api/v1/admin/portfolio */
  portfolio(): Observable<PortfolioView> {
    return this.http.get<PortfolioView>(apiUrl('/admin/portfolio'));
  }

  /** GET /api/v1/admin/audit-log */
  auditLog(query: AuditLogQuery = {}): Observable<AuditEntryPage> {
    return this.http.get<AuditEntryPage>(apiUrl('/admin/audit-log'), {
      params: toParams({ ...query }),
    });
  }
}
