import { TestBed } from '@angular/core/testing';
import { SessionService } from './session.service';

const USER = { id: 'u1', display_name: 'Asha', role: 'ADMIN' } as const;

describe('SessionService', () => {
  beforeEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('starts empty', () => {
    const session = TestBed.inject(SessionService);
    expect(session.token()).toBeNull();
    expect(session.user()).toBeNull();
    expect(session.isAuthenticated()).toBe(false);
    expect(session.role()).toBeNull();
  });

  it('exposes the role of the signed-in user and drops it on clear', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok-3', USER);
    expect(session.role()).toBe('ADMIN');
    session.clear();
    expect(session.role()).toBeNull();
  });

  it('stores and persists the session', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok-1', USER);
    expect(session.token()).toBe('tok-1');
    expect(session.user()).toEqual(USER);
    expect(session.isAuthenticated()).toBe(true);
    expect(sessionStorage.getItem('truelend.session')).toContain('tok-1');
  });

  it('allows a token without a user', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok-2');
    expect(session.user()).toBeNull();
  });

  it('restores from sessionStorage', () => {
    sessionStorage.setItem('truelend.session', JSON.stringify({ token: 'saved', user: USER }));
    const session = TestBed.inject(SessionService);
    expect(session.token()).toBe('saved');
    expect(session.user()).toEqual(USER);
  });

  it('restores a token stored without a user', () => {
    sessionStorage.setItem('truelend.session', JSON.stringify({ token: 'saved' }));
    expect(TestBed.inject(SessionService).user()).toBeNull();
  });

  it('ignores corrupt storage', () => {
    sessionStorage.setItem('truelend.session', '{not json');
    const session = TestBed.inject(SessionService);
    expect(session.token()).toBeNull();
    expect(sessionStorage.getItem('truelend.session')).toBeNull();
  });

  it('ignores stored data without a token', () => {
    sessionStorage.setItem('truelend.session', JSON.stringify({ user: USER }));
    expect(TestBed.inject(SessionService).token()).toBeNull();
  });

  it('clears the session', () => {
    const session = TestBed.inject(SessionService);
    session.setSession('tok', USER);
    session.clear();
    expect(session.token()).toBeNull();
    expect(session.user()).toBeNull();
    expect(sessionStorage.getItem('truelend.session')).toBeNull();
  });
});
