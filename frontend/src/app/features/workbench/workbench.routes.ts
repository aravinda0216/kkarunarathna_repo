import type { Routes } from '@angular/router';
import { ApplicationReviewPage } from './application-review.page';
import { QueuePage } from './queue.page';

export const routes: Routes = [
  { path: '', pathMatch: 'full', component: QueuePage },
  { path: ':id', component: ApplicationReviewPage },
];
