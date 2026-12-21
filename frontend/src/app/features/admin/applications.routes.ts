import type { Routes } from '@angular/router';
import { ApplicationsListPage } from './applications-list.page';

export const routes: Routes = [{ path: '', pathMatch: 'full', component: ApplicationsListPage }];
