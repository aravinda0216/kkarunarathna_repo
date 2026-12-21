import type { Routes } from '@angular/router';
import { OperationsHomePage } from './operations-home.page';

export const routes: Routes = [{ path: '', pathMatch: 'full', component: OperationsHomePage }];
