import type { HttpErrorResponse } from '@angular/common/http';
import type { ErrorCode } from '../models/enums';
import type { FieldError } from '../models/common.models';

/** Normalised API failure produced by the error interceptor. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: ErrorCode | 'NETWORK_ERROR',
    message: string,
    readonly details: Readonly<Record<string, unknown>> = {},
    readonly correlationId: string | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Converts an HttpErrorResponse (error envelope per api-contracts.md 1.4) to an ApiError. */
export function toApiError(response: HttpErrorResponse): ApiError {
  const correlationId = response.headers?.get('X-Correlation-ID') ?? null;
  const body: unknown = response.error;
  if (response.status === 0) {
    return new ApiError(0, 'NETWORK_ERROR', 'Unable to reach the server.', {}, correlationId);
  }
  if (isRecord(body) && typeof body['code'] === 'string' && typeof body['message'] === 'string') {
    const details = isRecord(body['details']) ? body['details'] : {};
    return new ApiError(
      response.status,
      body['code'] as ErrorCode,
      body['message'],
      details,
      correlationId,
    );
  }
  return new ApiError(
    response.status,
    'INTERNAL_ERROR',
    'Something went wrong. Please try again.',
    {},
    correlationId,
  );
}

/** Per-field validation messages from details.errors (422 VALIDATION_ERROR). */
export function fieldErrors(error: ApiError): FieldError[] {
  const errors = error.details['errors'];
  if (!Array.isArray(errors)) {
    return [];
  }
  return errors
    .filter(isRecord)
    .filter((e) => typeof e['field'] === 'string' && typeof e['message'] === 'string')
    .map((e) => ({ field: e['field'] as string, message: e['message'] as string }));
}

/** Reason codes from details.reason_codes (422 POLICY_VIOLATION). */
export function reasonCodes(error: ApiError): string[] {
  const codes = error.details['reason_codes'];
  return Array.isArray(codes) ? codes.filter((c): c is string => typeof c === 'string') : [];
}

/** Customer-facing messages from details.customer_messages. */
export function customerMessages(error: ApiError): string[] {
  const messages = error.details['customer_messages'];
  return Array.isArray(messages)
    ? messages.filter((m): m is string => typeof m === 'string')
    : [];
}
