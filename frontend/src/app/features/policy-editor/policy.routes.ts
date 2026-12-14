import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';

@Component({
  selector: 'tl-policy-landing',
  imports: [EmptyStateComponent, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header title="Policy editor" />
    <tl-empty-state title="Nothing here yet" message="Lending policy products and reason codes will be managed from this page." icon="tune" />
  `,
})
class PolicyLanding {}

/** Landing for the role home until its screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: PolicyLanding }];
