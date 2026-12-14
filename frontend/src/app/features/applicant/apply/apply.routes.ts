import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../../shared/components/empty-state.component';
import { PageHeaderComponent } from '../../../shared/components/page-header.component';

@Component({
  selector: 'tl-apply-landing',
  imports: [EmptyStateComponent, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header title="Apply for a loan" />
    <tl-empty-state title="Nothing here yet" message="Loan applications will be started from this page." icon="description" />
  `,
})
class ApplyLanding {}

/** Landing for the role home until its screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: ApplyLanding }];
