import type { Routes } from '@angular/router';
import { PortfolioPage } from './portfolio.page';

export const routes: Routes = [{ path: '', pathMatch: 'full', component: PortfolioPage }];
