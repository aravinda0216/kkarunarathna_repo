import { ChangeDetectionStrategy, Component } from '@angular/core';
import type { Routes } from '@angular/router';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';

@Component({
  selector: 'tl-admin-portfolio-landing',
  imports: [EmptyStateComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-empty-state
      title="Portfolio reports are not available yet"
      message="Portfolio figures will appear here once reporting is enabled."
      icon="insights"
    />
  `,
})
class AdminPortfolioLanding {}

/** Placeholder until the portfolio screens are built. */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: AdminPortfolioLanding }];
