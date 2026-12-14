// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { AuditAction, Role } from './enums';

export interface AuditEntryView {
  id: string;
  created_at: string;
  business_date: string;
  actor_id: string;
  actor_name: string | null;
  actor_role: Role | null;
  action: AuditAction;
  entity: string;
  entity_id: string;
  summary: string;
  changes: Record<string, unknown> | null;
  policy_version: number | null;
  correlation_id: string | null;
}

export interface AuditEntryPage {
  items: AuditEntryView[];
  total: number;
  limit: number;
  offset: number;
}
