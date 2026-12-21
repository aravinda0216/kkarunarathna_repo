import type { PolicyVersionSummary } from '../../core/models/policy.models';
import { publisherName, statusLabel } from './policy-format';

const BASE: PolicyVersionSummary = {
  version: 1,
  status: 'ACTIVE',
  published_by: 'u-policy-manager',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy',
  source: 'EDITOR',
};

describe('policy-format', () => {
  it('prefers the display name, then the seed label, then the user id', () => {
    expect(publisherName({ ...BASE, published_by_name: 'Priya Nair' })).toBe('Priya Nair');
    expect(publisherName({ ...BASE, source: 'SEED', published_by: 'system' })).toBe('System (seed)');
    expect(publisherName(BASE)).toBe('u-policy-manager');
  });

  it('labels the status', () => {
    expect(statusLabel(BASE)).toBe('Active');
    expect(statusLabel({ ...BASE, status: 'SUPERSEDED' })).toBe('Superseded');
  });
});
