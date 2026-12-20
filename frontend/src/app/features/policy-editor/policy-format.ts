import type { PolicyVersionSummary } from '../../core/models/policy.models';

/** Who published a version: the display name, else the seed label, else the user id. */
export function publisherName(version: PolicyVersionSummary): string {
  if (version.published_by_name !== null) {
    return version.published_by_name;
  }
  return version.source === 'SEED' ? 'System (seed)' : version.published_by;
}

/** Status label shown on a version (text plus icon, never colour alone). */
export function statusLabel(version: PolicyVersionSummary): string {
  return version.status === 'ACTIVE' ? 'Active' : 'Superseded';
}
