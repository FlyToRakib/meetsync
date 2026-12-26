import type { StartSession } from '@contracts';
import { create } from 'zustand';

/** The last meeting setup, so that the next meeting starts in one click. */
export interface Preferences {
  speak: boolean;
  review: boolean;
  voice: NonNullable<StartSession['voice']>;
  listen: NonNullable<StartSession['listen']>;
  notes: NonNullable<StartSession['notes_language']> | 'off';
  microphone: string;
  clientOutput: string;
  userOutput: string;
  silentOriginal: boolean;
}

const STORAGE_KEY = 'meeting';
const defaults: Preferences = {
  speak: false,
  review: false,
  voice: 'female',
  listen: 'off',
  notes: 'bn',
  microphone: '',
  clientOutput: '',
  userOutput: '',
  silentOriginal: false,
};

function read(): Preferences {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') as Partial<Preferences>;
    return { ...defaults, ...saved };
  } catch {
    return defaults;
  }
}

export const usePreferences = create<Preferences>(read);

export function setPreference(change: Partial<Preferences>): void {
  usePreferences.setState(change);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(usePreferences.getState()));
}
