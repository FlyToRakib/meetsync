import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { createInterface } from 'node:readline';
import type { ServiceState } from '@shared/ipc';

const MAX_RESTARTS = 3;
const RESTART_WINDOW_MS = 5 * 60_000;
const START_TIMEOUT_MS = 30_000;
const STOP_TIMEOUT_MS = 3_000;

export interface ServiceOptions {
  name: string;
  command: string;
  args?: string[];
  env?: NodeJS.ProcessEnv;
  restartDelayMs?: number;
  onState: (state: ServiceState) => void;
  onMessage: (message: Record<string, unknown>) => void;
}

/** Runs one helper program, reads its JSON lines and restarts it after a crash. */
export class Service {
  private child: ChildProcessWithoutNullStreams | null = null;
  private restarts: number[] = [];
  private stopping = false;
  private restartTimer: NodeJS.Timeout | undefined;

  constructor(private readonly options: ServiceOptions) {}

  start(): void {
    this.stopping = false;
    this.restarts = [];
    this.options.onState('starting');
    this.launch();
  }

  send(message: object): void {
    if (this.child?.stdin.writable) this.child.stdin.write(`${JSON.stringify(message)}\n`);
  }

  /** Closing stdin asks the program to finish; it is killed only if it does not. */
  async stop(): Promise<void> {
    this.stopping = true;
    clearTimeout(this.restartTimer);
    const child = this.child;
    if (!child) return;
    await new Promise<void>((resolve) => {
      const timer = setTimeout(() => child.kill('SIGKILL'), STOP_TIMEOUT_MS);
      child.once('close', () => {
        clearTimeout(timer);
        resolve();
      });
      child.stdin.end();
    });
  }

  private launch(): void {
    const { name, command, args = [], env = process.env } = this.options;
    const child = spawn(command, args, { env, stdio: 'pipe', windowsHide: true });
    this.child = child;
    const startTimer = setTimeout(() => child.kill('SIGKILL'), START_TIMEOUT_MS);
    let finished = false;

    const finish = (reason: string): void => {
      // A program that cannot start emits "error", sometimes followed by "close".
      if (finished) return;
      finished = true;
      clearTimeout(startTimer);
      if (this.child === child) this.child = null;
      if (this.stopping) return;
      console.error(`[${name}] stopped: ${reason}`);
      this.scheduleRestart();
    };

    child.once('error', (error) => {
      finish(error.message);
    });
    child.once('close', (code, signal) => {
      finish(signal ?? `exit code ${code ?? 'unknown'}`);
    });
    // Writing to a program that has just crashed must not crash the app.
    child.stdin.on('error', () => undefined);
    child.stderr.on('data', (data: Buffer) => {
      console.error(`[${name}] ${data.toString().trimEnd()}`);
    });
    createInterface({ input: child.stdout }).on('line', (line) => {
      const message = parseMessage(line);
      if (!message) return;
      this.options.onMessage(message);
      if (message.event === 'ready') {
        clearTimeout(startTimer);
        this.options.onState('ready');
      }
    });
  }

  private scheduleRestart(): void {
    const now = Date.now();
    this.restarts = this.restarts.filter((time) => now - time < RESTART_WINDOW_MS);
    if (this.restarts.length >= MAX_RESTARTS) {
      this.options.onState('failed');
      return;
    }
    this.restarts.push(now);
    this.options.onState('restarting');
    this.restartTimer = setTimeout(() => {
      this.launch();
    }, this.options.restartDelayMs ?? 500);
  }
}

export function parseMessage(line: string): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(line);
    return typeof value === 'object' && value !== null && !Array.isArray(value)
      ? (value as Record<string, unknown>)
      : null;
  } catch {
    return null;
  }
}
