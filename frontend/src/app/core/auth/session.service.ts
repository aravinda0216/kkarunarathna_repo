import { Injectable, computed, signal } from '@angular/core';
import type { UserView } from '../models/auth.models';
import type { Role } from '../models/enums';

const STORAGE_KEY = 'truelend.session';

interface StoredSession {
  token: string;
  user: UserView | null;
}

/** Holds the bearer token and signed-in user; persisted in sessionStorage. */
@Injectable({ providedIn: 'root' })
export class SessionService {
  private readonly tokenSignal = signal<string | null>(null);
  private readonly userSignal = signal<UserView | null>(null);

  readonly token = this.tokenSignal.asReadonly();
  readonly user = this.userSignal.asReadonly();
  readonly role = computed<Role | null>(() => this.userSignal()?.role ?? null);
  readonly isAuthenticated = computed(() => this.tokenSignal() !== null);

  constructor() {
    this.restore();
  }

  setSession(token: string, user: UserView | null = null): void {
    this.tokenSignal.set(token);
    this.userSignal.set(user);
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ token, user } satisfies StoredSession));
  }

  clear(): void {
    this.tokenSignal.set(null);
    this.userSignal.set(null);
    sessionStorage.removeItem(STORAGE_KEY);
  }

  private restore(): void {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw === null) {
      return;
    }
    try {
      const stored = JSON.parse(raw) as Partial<StoredSession>;
      if (typeof stored.token === 'string') {
        this.tokenSignal.set(stored.token);
        this.userSignal.set(stored.user ?? null);
      }
    } catch {
      sessionStorage.removeItem(STORAGE_KEY);
    }
  }
}
