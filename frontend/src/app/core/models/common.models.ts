// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { ErrorCode } from './enums';

/** Decimal string, exactly 2 dp (responses) Pattern: ^-?\d{1,12}\.\d{2}$ */
export type Money = string;

/** Decimal string input; JSON numbers rejected with 422 Pattern: ^\d{1,12}(\.\d{1,2})?$ */
export type MoneyInput = string;

/** Annual percent, 2 dp Pattern: ^\d{1,2}\.\d{2}$ */
export type Rate = string;

/** Rate input, up to 2 dp. Pattern: ^\d{1,2}(\.\d{1,2})?$ */
export type RateInput = string;

export interface Error {
  code: ErrorCode;
  message: string;
  details: Record<string, unknown>;
}

export interface FieldError {
  field: string;
  message: string;
}

export interface HealthResponse {
  status: 'ok';
}

/** API error body (alias avoids shadowing the global Error at call sites). */
export type ErrorBody = Error;

/** Generic paginated collection envelope (api-contracts.md section 1.5). */
export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
