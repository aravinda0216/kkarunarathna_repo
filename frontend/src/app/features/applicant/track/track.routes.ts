import type { Routes } from '@angular/router';
import { TrackDetailPage } from './track-detail.page';
import { TrackPage } from './track.page';
import { TrackStore } from './track.store';

export const routes: Routes = [
  {
    path: '',
    component: TrackPage,
    providers: [TrackStore],
    children: [{ path: ':applicationId', component: TrackDetailPage }],
  },
];
