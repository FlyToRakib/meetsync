import type { MeetSyncApi } from '@shared/ipc';

declare global {
  interface Window {
    meetsync: MeetSyncApi;
  }
}
