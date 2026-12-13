import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';

@Component({
  selector: 'tl-admin-applications-landing',
  imports: [EmptyStateComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-empty-state
      title="No applications to show yet"
      message="All applications will be listed on this page."
      icon="list_alt"
    />
  `,
})
class AdminApplicationsLanding {}

/** Landing for the role home until its screens are built. */
export const routes: Routes = [
  { path: '', pathMatch: 'full', component: AdminApplicationsLanding },
];
