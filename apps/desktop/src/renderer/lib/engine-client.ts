import type { Event as EngineEvent } from '@contracts';
import type { EngineConnection } from '@shared/ipc';

const RECONNECT_MS = 1_000;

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
