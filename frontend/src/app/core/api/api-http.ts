import { HttpParams } from '@angular/common/http';
import { environment } from '../../../environments/environment';

export type QueryValue = string | number | boolean | readonly (string | number | boolean)[] | null | undefined;

/** Builds an absolute-or-same-origin API URL. */
export function apiUrl(path: string): string {
  return `${environment.apiBaseUrl}/api/v1${path}`;
}

/** Converts a query object to HttpParams; arrays repeat the key, nullish values are skipped. */
export function toParams(query: Readonly<Record<string, QueryValue>> = {}): HttpParams {
  let params = new HttpParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined) {
      continue;
    }
    const values = Array.isArray(value) ? value : [value];
    for (const item of values) {
      params = params.append(key, String(item));
    }
  }
  return params;
}

export interface PageQuery {
  limit?: number;
  offset?: number;
}
