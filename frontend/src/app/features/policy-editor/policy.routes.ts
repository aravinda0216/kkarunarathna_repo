import type { Routes } from '@angular/router';
import { PolicyEditorPage } from './policy-editor.page';
import { PolicyHistoryPage } from './policy-history.page';
import { PolicyVersionViewPage } from './policy-version-view.page';

/** Policy Editor (POLICY_MANAGER; guarded in app.routes.ts): editor, history and read-only versions. */
export const routes: Routes = [
  { path: '', pathMatch: 'full', component: PolicyEditorPage },
  { path: 'history', component: PolicyHistoryPage },
  { path: 'versions/:version', component: PolicyVersionViewPage },
];
