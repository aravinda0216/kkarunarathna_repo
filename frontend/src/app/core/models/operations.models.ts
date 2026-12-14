// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { Money } from './common.models';
import type { Bucket } from './enums';

export interface BucketChange {
  loan_id: string;
  from_bucket: Bucket;
  to_bucket: Bucket;
  dpd: number;
}

export interface BucketCounts {
  CURRENT: number;
  DPD_30: number;
  DPD_60: number;
  DPD_90: number;
  NPA: number;
}

export interface EodResult {
  business_date: string;
  loans_processed: number;
  bucket_changes: number;
  changes: BucketChange[];
  counts_by_bucket: BucketCounts;
  last_eod_run_at: string;
}

export interface ProductAggregate {
  product_code: string;
  product_name: string;
  loan_count: number;
  outstanding_principal: Money;
}

export interface BucketAggregate {
  bucket: Bucket;
  loan_count: number;
  outstanding_principal: Money;
}

export interface PortfolioView {
  business_date: string;
  active_loan_count: number;
  total_outstanding_principal: Money;
  total_overdue: Money;
  by_product: ProductAggregate[];
  by_bucket: BucketAggregate[];
}
