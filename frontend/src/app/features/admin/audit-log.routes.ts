import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';

@Component({
  selector: 'tl-admin-audit-log-landing',
  imports: [EmptyStateComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-empty-state
      title="No audit entries to show yet"
      message="Changes to applications and policies will be recorded here."
      icon="history"
    />
  `,
})
class AdminAuditLogLanding {}

/** Placeholder until the audit log screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: AdminAuditLogLanding }];
