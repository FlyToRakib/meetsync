import type {
  DownloadProgress,
  EngineStatus,
  Event as EngineEvent,
  MeetingDetail,
  NotesProgress,
  Segment,
  VoiceState,
} from '@contracts';
import { useEffect, useState } from 'react';
import { create } from 'zustand';
import type { AppState, AudioDevice, AudioErrorCode, AudioEvent } from '@shared/ipc';
import { call, EngineError, followEngine } from './engine-client';

interface Store {
  services: AppState;
  status: EngineStatus | null;
  devices: AudioDevice[];
  levels: { microphone: number; meeting: number };
  speaking: { client: boolean; user: boolean };
  audioError: AudioErrorCode | null;
  /** The meeting app hears the user's real microphone, although it should not. */
  wrongMicrophone: { app: string; microphone: string } | null;
  /** Sentences of the running meeting. */
  segments: Segment[];
  voices: Record<number, VoiceState>;
  behind: boolean;
  download: DownloadProgress | null;
  notes: Record<number, NotesProgress>;
  /** Raised when saved meetings change, so that open pages read them again. */
  revision: number;
}

const silent = { microphone: 0, meeting: 0 };
const quiet = { client: false, user: false };

export const useStore = create<Store>(() => ({
  services: { engine: 'starting', audio: 'starting', connection: null, live: null, update: null },
  status: null,
  devices: [],
  levels: silent,
  speaking: quiet,
  audioError: null,
  wrongMicrophone: null,
  segments: [],
  voices: {},
  behind: false,
  download: null,
  notes: {},
  revision: 0,
}));

const { getState, setState } = useStore;

export function engine<Value = null>(
  method: Parameters<typeof call>[1],
  path: string,
  body?: object,
): Promise<Value> {
  return call<Value>(getState().services.connection, method, path, body);
}

/** Read something from the engine, and read it again whenever saved meetings change. */
// eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- the caller names the contract type
export function useEngine<Value>(path: string | null): {
  value: Value | null;
  error: string | null;
} {
  const connection = useStore((state) => state.services.connection);
  const revision = useStore((state) => state.revision);
  const [result, setResult] = useState<{
    path: string;
    value: Value | null;
    error: string | null;
  }>();
  useEffect(() => {
    if (!connection || path === null) return;
    let current = true;
    call<Value>(connection, 'GET', path).then(
      (value) => {
        if (current) setResult({ path, value, error: null });
      },
      (error: unknown) => {
        const code = error instanceof EngineError ? error.code : 'failed';
        if (current) setResult({ path, value: null, error: code });
      },
    );
    return () => {
      current = false;
    };
  }, [connection, path, revision]);
  // An answer for the page before this one must not be shown.
  return result?.path === path ? result : { value: null, error: null };
}

export function refresh(): void {
  setState(({ revision }) => ({ revision: revision + 1 }));
}

async function readStatus(): Promise<void> {
  try {
    setState({ status: await engine<EngineStatus>('GET', '/status') });
  } catch {
    // The next connection reads it again.
  }
}

async function readLiveMeeting(): Promise<void> {
  const { live } = getState().services;
  if (!live) return;
  try {
    const { segments } = await engine<MeetingDetail>('GET', `/meetings/${live.meetingId}`);
    setState({ segments });
  } catch {
    // New sentences still arrive as events.
  }
}

function onEngineEvent({ body }: EngineEvent): void {
  const liveId = getState().services.live?.meetingId;
  switch (body.type) {
    case 'engine_ready':
    case 'resync_required':
      void readStatus();
      void readLiveMeeting();
      refresh();
      break;
    case 'status_changed':
      void readStatus();
      break;
    case 'download_progress':
      setState({ download: body });
      break;
    case 'segment_added':
      if (body.meeting_id === liveId) {
        setState(({ segments }) => ({
          // A reconnect can repeat a sentence that was just read.
          segments: [...segments.filter(({ id }) => id !== body.segment.id), body.segment].sort(
            (a, b) => a.start_ms - b.start_ms,
          ),
        }));
      }
      break;
    case 'segment_translated':
      setState(({ segments }) => ({
        segments: segments.map((segment) =>
          segment.id === body.segment_id ? { ...segment, other_text: body.text } : segment,
        ),
      }));
      break;
    case 'voice_state':
      setState(({ voices }) => ({ voices: { ...voices, [body.segment_id]: body } }));
      break;
    case 'session_behind':
      setState({ behind: body.behind });
      break;
    case 'notes_progress':
      setState(({ notes }) => ({ notes: { ...notes, [body.meeting_id]: body } }));
      break;
    case 'meeting_changed':
      refresh();
      break;
  }
}

function onAudioEvent(event: AudioEvent): void {
  switch (event.event) {
    case 'devices':
      setState({ devices: event.devices });
      break;
    case 'levels':
      setState({ levels: { microphone: event.microphone, meeting: event.meeting } });
      break;
    case 'speaking':
      setState({ speaking: { client: event.client, user: event.user } });
      break;
    case 'wrong_microphone':
      setState({
        wrongMicrophone:
          event.app && event.microphone ? { app: event.app, microphone: event.microphone } : null,
      });
      break;
    case 'started':
      setState({ audioError: null, wrongMicrophone: null });
      break;
    case 'stopped':
      setState({ levels: silent, speaking: quiet, wrongMicrophone: null });
      break;
    case 'error':
      if (event.code !== 'invalid_command') setState({ audioError: event.code });
      break;
  }
}

/** Connect the store to the main process and the engine. Call once. */
export function connectStore(): void {
  let port: number | undefined;
  let stopFollowing: (() => void) | undefined;

  const applyState = (services: AppState): void => {
    const before = getState().services;
    setState({ services });
    if (services.audio === 'ready' && before.audio !== 'ready') void window.meetsync.listDevices();
    if (services.live?.meetingId !== before.live?.meetingId) {
      setState({ segments: [], voices: {}, behind: false });
      void readLiveMeeting();
      refresh();
    }

    const { connection } = services;
    if (connection?.port === port) return;
    port = connection?.port;
    stopFollowing?.();
    stopFollowing = connection ? followEngine(connection, onEngineEvent) : undefined;
  };

  window.meetsync.onAudio(onAudioEvent);
  window.meetsync.onState(applyState);
  void window.meetsync.getState().then(applyState);
}
