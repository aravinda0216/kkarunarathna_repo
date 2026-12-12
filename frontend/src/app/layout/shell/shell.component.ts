import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { ToolbarComponent } from '../toolbar/toolbar.component';

/** Application frame: skip link, toolbar and the single <main> landmark hosting routed pages. */
@Component({
  selector: 'tl-shell',
  imports: [RouterOutlet, ToolbarComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <tl-toolbar />
    <main id="main-content" class="content" tabindex="-1">
      <router-outlet />
    </main>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      min-height: 100vh;
      background: var(--tl-page-bg);
      color: var(--mat-sys-on-surface);
    }
    .content {
      flex: 1 1 auto;
      box-sizing: border-box;
      width: 100%;
      max-width: 1280px;
      margin: 0 auto;
      padding: 24px;
    }
    @media (max-width: 720px) {
      .content {
        padding: 16px 12px;
      }
    }
    .content:focus {
      outline: none;
    }
    .skip-link {
      position: absolute;
      left: 8px;
      top: -48px;
      z-index: 10;
      padding: 8px 16px;
      border-radius: 4px;
      background: var(--mat-sys-surface);
      color: var(--mat-sys-primary);
      box-shadow: 0 1px 3px rgba(16, 24, 40, 0.2);
    }
    .skip-link:focus {
      top: 8px;
    }
  `,
})
export class ShellComponent {}
