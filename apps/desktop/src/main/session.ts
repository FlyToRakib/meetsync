import type { Meeting, Session, StartSession } from '@contracts';
import type { AppState, LiveSession, Result, SessionOptions, VoiceMode } from '@shared/ipc';

const HELPER_STOP_MS = 1_000;

interface SessionServices {
  state: () => AppState;
  update: (live: LiveSession | null) => void;
  audio: (command: object) => void;
}

/**
 * Keeps one meeting running across the engine and the audio helper.
 * If either restarts, the meeting continues with the same settings.
 */
export class SessionController {
  private options: SessionOptions | null = null;
  private busy = false;
  private onStopped: (() => void) | null = null;

  constructor(private readonly services: SessionServices) {}

  async start(options: SessionOptions): Promise<Result> {
    if (this.busy || this.live) return 'session_running';
    this.busy = true;
    try {
      const session = await this.open(options, null);
      if (typeof session === 'string') return session;
      this.options = options;
      this.services.update({
        meetingId: session.meeting.id,
        startedAt: session.meeting.started_at,
        speak: options.speak,
        listen: options.listen,
        mode: options.speak ? 'ai' : 'real',
        paused: false,
      });
      this.capture(session, options);
      return null;
    } finally {
      this.busy = false;
    }
  }

  async stop(): Promise<Result> {
    if (!this.live || this.busy) return 'no_session';
    this.busy = true;
    try {
      // The helper finishes first, so that the last words still reach the engine.
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, HELPER_STOP_MS);
        this.onStopped = () => {
          clearTimeout(timer);
          resolve();
        };
        this.services.audio({ cmd: 'stop' });
      });
      this.onStopped = null;
      const result = await this.call('POST', '/session/stop');
      this.options = null;
      this.services.update(null);
      // Without the engine the text is already saved, and is recovered when it starts.
      return typeof result === 'string' && result !== 'offline' ? result : null;
    } finally {
      this.busy = false;
    }
  }

  async pause(paused: boolean): Promise<Result> {
    const result = await this.call('POST', '/session/pause', { paused });
    if (typeof result === 'string') return result;
    if (this.live) this.services.update({ ...this.live, paused });
    return null;
  }

  async setMode(mode: VoiceMode): Promise<void> {
    if (!this.live?.speak) return;
    // The helper changes at once, even when the engine is not answering.
    this.services.audio({ cmd: 'set_mode', mode });
    this.services.update({ ...this.live, mode });
    await this.call('POST', '/session/mode', { mode });
  }

  helperStopped(): void {
    this.onStopped?.();
  }

  /** The engine or the helper has started again during a meeting. */
  async recover(): Promise<void> {
    const { live, options } = this;
    const { engine, audio, connection } = this.services.state();
    if (!live || !options || this.busy || engine !== 'ready' || audio !== 'ready' || !connection) {
      return;
    }
    this.busy = true;
    try {
      const session = await this.open(options, live.meetingId);
      if (typeof session === 'string') {
        // The text so far is saved. Without the engine, nothing more can be heard.
        this.services.audio({ cmd: 'stop' });
        this.options = null;
        this.services.update(null);
        return;
      }
      this.capture(session, options, live.mode);
      if (options.speak) await this.call('POST', '/session/mode', { mode: live.mode });
      if (live.paused) await this.call('POST', '/session/pause', { paused: true });
    } finally {
      this.busy = false;
    }
  }

  private get live(): LiveSession | null {
    return this.services.state().live;
  }

  private open(options: SessionOptions, resume: number | null): Promise<Session | string> {
    const { notes, notes_language, speak, review, voice, listen } = options;
    const body: StartSession = { notes, notes_language, speak, review, voice, listen, resume };
    return this.call<Session>('POST', '/session', body);
  }

  private capture(session: Session, options: SessionOptions, mode?: VoiceMode): void {
    this.services.audio({
      cmd: 'start',
      microphone: options.microphone,
      meeting: true,
      engine: { port: session.audio_port, token: session.audio_token },
      client_output: options.speak ? options.clientOutput : null,
      user_output:
        options.listen === 'voice'
          ? { device: options.userOutput, original: options.original }
          : null,
      mode: mode ?? (options.speak ? 'ai' : 'real'),
    });
  }

  /** The answer, or a short code when it failed. */
  private async call<Value = Meeting>(
    method: string,
    path: string,
    body?: object,
  ): Promise<Value | string> {
    const { connection } = this.services.state();
    if (!connection) return 'offline';
    try {
      const response = await fetch(`http://127.0.0.1:${connection.port}/v1${path}`, {
        method,
        headers: {
          authorization: `Bearer ${connection.token}`,
          'content-type': 'application/json',
        },
        body: body ? JSON.stringify(body) : null,
      });
      const value = (await response.json()) as Value & { code?: string };
      return response.ok ? value : (value.code ?? 'failed');
    } catch {
      return 'offline';
    }
  }
}
