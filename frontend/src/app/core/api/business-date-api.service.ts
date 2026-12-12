import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { AdvanceBusinessDateRequest, BusinessDateView } from '../models/auth.models';
import { apiUrl } from './api-http';

@Injectable({ providedIn: 'root' })
export class BusinessDateApiService {
  private readonly http = inject(HttpClient);

  /** GET /api/v1/business-date */
  get(): Observable<BusinessDateView> {
    return this.http.get<BusinessDateView>(apiUrl('/business-date'));
  }

  /** POST /api/v1/business-date/advance */
  advance(request: AdvanceBusinessDateRequest): Observable<BusinessDateView> {
    return this.http.post<BusinessDateView>(apiUrl('/business-date/advance'), request);
  }
}
