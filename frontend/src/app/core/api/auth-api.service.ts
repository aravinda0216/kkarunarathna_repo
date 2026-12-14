import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { SignInRequest, SignInResponse, UserPage, MeView } from '../models/auth.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

@Injectable({ providedIn: 'root' })
export class AuthApiService {
  private readonly http = inject(HttpClient);

  /** GET /api/v1/auth/users */
  listUsers(query: PageQuery = {}): Observable<UserPage> {
    return this.http.get<UserPage>(apiUrl('/auth/users'), { params: toParams({ ...query }) });
  }

  /** POST /api/v1/auth/sign-in */
  signIn(request: SignInRequest): Observable<SignInResponse> {
    return this.http.post<SignInResponse>(apiUrl('/auth/sign-in'), request);
  }

  /** POST /api/v1/auth/sign-out */
  signOut(): Observable<void> {
    return this.http.post<void>(apiUrl('/auth/sign-out'), null);
  }

  /** GET /api/v1/auth/me */
  me(): Observable<MeView> {
    return this.http.get<MeView>(apiUrl('/auth/me'));
  }
}
