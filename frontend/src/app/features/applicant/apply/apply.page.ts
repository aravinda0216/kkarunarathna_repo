import { ChangeDetectionStrategy, Component, ElementRef, Injector, OnInit, afterNextRender, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { catchError, forkJoin, of } from 'rxjs';
import { AuthApiService } from '../../../core/api/auth-api.service';
import { CatalogueApiService } from '../../../core/api/catalogue-api.service';
import type { ApplicationDetail } from '../../../core/models/application.models';
import type { ApplicantProfileView } from '../../../core/models/auth.models';
import type { Catalogue, CatalogueProduct } from '../../../core/models/catalogue.models';
import { ApplicantMastheadComponent } from '../../../shared/components/applicant-masthead.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { ApplicationFormComponent } from './application-form.component';
import { ProductCardComponent } from './product-card.component';
import { SubmissionResultComponent } from './submission-result.component';

type LoadState = 'loading' | 'ready' | 'failed';
type Step = 1 | 2 | 3;

const STEPS: readonly string[] = ['Choose product', 'Your details', 'Decision & documents'];

/** Applicant Apply screen: catalogue, application form, then decision and document upload. */
@Component({
  selector: 'tl-apply-page',
  imports: [
    MatButtonModule,
    ApplicantMastheadComponent,
    ApplicationFormComponent,
    EmptyStateComponent,
    ErrorAlertComponent,
    ProductCardComponent,
    SubmissionResultComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './apply.page.html',
  styleUrl: './apply.page.scss',
})
export class ApplyPage implements OnInit {
  private readonly catalogueApi = inject(CatalogueApiService);
  private readonly authApi = inject(AuthApiService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  protected readonly steps = STEPS;
  protected readonly loadState = signal<LoadState>('loading');
  protected readonly catalogue = signal<Catalogue | null>(null);
  protected readonly profile = signal<ApplicantProfileView | null>(null);
  protected readonly product = signal<CatalogueProduct | null>(null);
  protected readonly result = signal<ApplicationDetail | null>(null);

  protected readonly step = computed<Step>(() => (this.result() ? 3 : this.product() ? 2 : 1));
  protected readonly title = computed(() => {
    switch (this.step()) {
      case 3:
        return 'Application submitted';
      case 2:
        return `Apply: ${this.product()?.product_name ?? ''}`;
      default:
        return 'Choose a loan';
    }
  });
  protected readonly subtitle = computed(() =>
    this.step() === 1 && this.catalogue()
      ? `Terms from lending policy v${this.catalogue()?.policy_version}. Pick a product to start your application.`
      : null,
  );

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loadState.set('loading');
    forkJoin({
      catalogue: this.catalogueApi.get(),
      me: this.authApi.me().pipe(catchError(() => of(null))),
    }).subscribe({
      next: ({ catalogue, me }) => {
        this.catalogue.set(catalogue);
        this.profile.set(me?.profile ?? null);
        this.loadState.set('ready');
      },
      error: () => this.loadState.set('failed'),
    });
  }

  protected choose(product: CatalogueProduct): void {
    this.product.set(product);
    this.focusHeading();
  }

  protected backToCatalogue(): void {
    this.product.set(null);
    this.focusHeading();
  }

  protected submitted(application: ApplicationDetail): void {
    this.result.set(application);
    this.focusHeading();
  }

  protected startAnother(): void {
    this.result.set(null);
    this.product.set(null);
    this.focusHeading();
  }

  private focusHeading(): void {
    afterNextRender(
      () => this.host.nativeElement.querySelector<HTMLElement>('[data-focus-target]')?.focus(),
      { injector: this.injector },
    );
  }
}
