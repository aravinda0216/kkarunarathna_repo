import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Catalogue } from '../models/catalogue.models';
import { apiUrl } from './api-http';

@Injectable({ providedIn: 'root' })
export class CatalogueApiService {
  private readonly http = inject(HttpClient);

  /** GET /api/v1/catalogue */
  get(): Observable<Catalogue> {
    return this.http.get<Catalogue>(apiUrl('/catalogue'));
  }
}
