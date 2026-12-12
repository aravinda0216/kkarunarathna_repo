import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { EodResult } from '../models/operations.models';
import { apiUrl } from './api-http';

@Injectable({ providedIn: 'root' })
export class OperationsApiService {
  private readonly http = inject(HttpClient);

  /** POST /api/v1/operations/eod */
  runEndOfDay(): Observable<EodResult> {
    return this.http.post<EodResult>(apiUrl('/operations/eod'), null);
  }
}
