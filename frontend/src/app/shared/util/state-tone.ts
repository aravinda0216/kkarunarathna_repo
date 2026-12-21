import type { ApplicationState } from '../../core/models/enums';
import type { StatusTone } from '../components/status-chip.component';

const TONES: Record<ApplicationState, StatusTone> = {
  SUBMITTED: 'info',
  SCORED: 'info',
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

/** Chip tone for an application state (text and icon always accompany the colour). */
export function stateTone(state: ApplicationState): StatusTone {
  return TONES[state];
}
