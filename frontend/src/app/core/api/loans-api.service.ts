import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Bucket, LoanState } from '../models/enums';
import type {
  DisburseRequest,
  DisbursementResult,
  LoanDetail,
  LoanPage,
  RepaymentPage,
  RepaymentRequest,
  RepaymentResult,
  ScheduleView,
} from '../models/loan.models';
import { apiUrl, toParams, type PageQuery } from './api-http';

export interface LoanListQuery extends PageQuery {
  status?: readonly LoanState[];
  bucket?: readonly Bucket[];
  product?: string;
  q?: string;
}

@Injectable({ providedIn: 'root' })
export class LoansApiService {
  private readonly http = inject(HttpClient);

  private loanUrl(loanId: string, suffix = ''): string {
    return apiUrl(`/loans/${encodeURIComponent(loanId)}${suffix}`);
  }

  /** GET /api/v1/loans */
  list(query: LoanListQuery = {}): Observable<LoanPage> {
    return this.http.get<LoanPage>(apiUrl('/loans'), { params: toParams({ ...query }) });
  }

  /** GET /api/v1/loans/{loan_id} */
  get(loanId: string): Observable<LoanDetail> {
    return this.http.get<LoanDetail>(this.loanUrl(loanId));
  }

  /** GET /api/v1/loans/{loan_id}/schedule */
  schedule(loanId: string): Observable<ScheduleView> {
    return this.http.get<ScheduleView>(this.loanUrl(loanId, '/schedule'));
  }

  /** GET /api/v1/loans/{loan_id}/repayments */
  listRepayments(loanId: string, query: PageQuery = {}): Observable<RepaymentPage> {
    return this.http.get<RepaymentPage>(this.loanUrl(loanId, '/repayments'), {
      params: toParams({ ...query }),
    });
  }

  /** POST /api/v1/loans/{loan_id}/repayments */
  postRepayment(loanId: string, request: RepaymentRequest): Observable<RepaymentResult> {
    return this.http.post<RepaymentResult>(this.loanUrl(loanId, '/repayments'), request);
  }

  /** GET /api/v1/disbursements/pending */
  listPendingDisbursements(query: PageQuery = {}): Observable<LoanPage> {
    return this.http.get<LoanPage>(apiUrl('/disbursements/pending'), {
      params: toParams({ ...query }),
    });
  }

  /** POST /api/v1/loans/{loan_id}/disburse */
  disburse(loanId: string, request: DisburseRequest): Observable<DisbursementResult> {
    return this.http.post<DisbursementResult>(this.loanUrl(loanId, '/disburse'), request);
  }
}
