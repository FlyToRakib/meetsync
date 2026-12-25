import type { Event as EngineEvent } from '@contracts';
import type { EngineConnection } from '@shared/ipc';

const RECONNECT_MS = 1_000;

export class EngineError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

/** Call the engine. Fails with a short code that the interface can explain. */
export async function call<Value>(
  connection: EngineConnection | null,
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  body?: object,
): Promise<Value> {
  if (!connection) throw new EngineError('offline');
  let response: Response;
  try {
    response = await fetch(`http://127.0.0.1:${connection.port}/v1${path}`, {
      method,
      headers: {
        authorization: `Bearer ${connection.token}`,
        ...(body && { 'content-type': 'application/json' }),
      },
      ...(body && { body: JSON.stringify(body) }),
    });
  } catch {
    throw new EngineError('offline');
  }
  const json = response.headers.get('content-type')?.startsWith('application/json');
  const value = (await (json ? response.json() : response.text())) as Value & { code?: string };
  if (!response.ok) throw new EngineError(value.code ?? 'failed');
  return value;
}

/** Follow engine events. After a dropped connection, continue from the last event seen. */
export function followEngine(
  connection: EngineConnection,
  onEvent: (event: EngineEvent) => void,
): () => void {
  let lastSeq = 0;
  let closed = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let socket: WebSocket;

  const connect = (): void => {
    socket = new WebSocket(`ws://127.0.0.1:${connection.port}/v1/events`);
    socket.onopen = () => {
      socket.send(JSON.stringify({ type: 'hello', token: connection.token, last_seq: lastSeq }));
    };
    socket.onmessage = ({ data }: MessageEvent<string>) => {
      const event = JSON.parse(data) as EngineEvent;
      lastSeq = event.seq;
      onEvent(event);
    };
    socket.onclose = () => {
      if (!closed) timer = setTimeout(connect, RECONNECT_MS);
    };
  };

  connect();
  return () => {
    closed = true;
    clearTimeout(timer);
    socket.close();
  };
}
