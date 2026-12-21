import type { ApplicationState, DecisionOutcome } from '../../core/models/enums';
import type { StatusTone } from '../../shared/components/status-chip.component';

const STATE_TONES: Record<ApplicationState, StatusTone> = {
  SUBMITTED: 'neutral',
  SCORED: 'neutral',
  AUTO_APPROVED: 'success',
  AUTO_REJECTED: 'error',
  MANUAL_REVIEW: 'warning',
  OVERRIDDEN: 'info',
  DOCS_PENDING: 'warning',
  DOCS_VERIFIED: 'success',
  APPROVED: 'success',
  REJECTED: 'error',
  DISBURSED: 'success',
  ACTIVE: 'success',
  CLOSED: 'neutral',
};

export const OUTCOME_LABELS: Record<DecisionOutcome, string> = {
  AUTO_APPROVE: 'Auto approve',
  AUTO_REJECT: 'Auto reject',
  MANUAL_REVIEW: 'Manual review',
  APPROVE: 'Approve',
  REJECT: 'Reject',
  OVERRIDE: 'Override',
};

/** Chip tone for an application state (text and icon always accompany the colour). */
export function stateTone(state: ApplicationState): StatusTone {
  return STATE_TONES[state];
}

export function isApplicationState(value: string | null): value is ApplicationState {
  return value !== null && Object.hasOwn(STATE_TONES, value);
}
