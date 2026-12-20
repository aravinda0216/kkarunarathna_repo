import type { Bucket } from '../../core/models/enums';
import type { StatusTone } from '../../shared/components/status-chip.component';

const TONES: Record<Bucket, StatusTone> = {
  CURRENT: 'success',
  DPD_30: 'warning',
  DPD_60: 'warning',
  DPD_90: 'error',
  NPA: 'error',
};

/** Chip tone for a delinquency bucket (the label text always accompanies the colour). */
export function bucketTone(bucket: Bucket): StatusTone {
  return TONES[bucket];
}
