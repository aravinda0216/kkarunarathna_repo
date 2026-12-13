import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';

@Component({
  selector: 'tl-operations-landing',
  imports: [EmptyStateComponent, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header title="Repayments and end of day" />
    <tl-empty-state title="Nothing here yet" message="Repayments and the end-of-day run will be handled from this page." icon="account_balance" />
  `,
})
class OperationsLanding {}

/** Landing for the role home until its screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: OperationsLanding }];
