import type { Routes } from '@angular/router';
import { RepayPage } from './repay.page';
import { RepayStore } from './repay.store';

export const routes: Routes = [{ path: '', component: RepayPage, providers: [RepayStore] }];
