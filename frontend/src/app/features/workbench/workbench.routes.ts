import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';

@Component({
  selector: 'tl-workbench-landing',
  imports: [EmptyStateComponent, PageHeaderComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-page-header title="Underwriter workbench" />
    <tl-empty-state title="Nothing here yet" message="Applications awaiting review will be listed on this page." icon="fact_check" />
  `,
})
class WorkbenchLanding {}

/** Landing for the role home until its screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: WorkbenchLanding }];
