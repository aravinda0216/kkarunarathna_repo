import type { Routes } from '@angular/router';
import { PolicyEditorPage } from './policy-editor.page';

/** Policy Editor (POLICY_MANAGER; guarded in app.routes.ts). */
export const routes: Routes = [{ path: '', pathMatch: 'full', component: PolicyEditorPage }];
