import { afterEach, expect, test, vi } from 'vitest';
import type { ServiceState } from '@shared/ipc';
import { parseMessage, Service } from '../../src/main/supervisor';

const services: Service[] = [];

function run(script: string, command = process.execPath) {
  const states: ServiceState[] = [];
  const messages: Record<string, unknown>[] = [];
  const service = new Service({
    name: 'test',
    command,
    args: ['-e', script],
    restartDelayMs: 10,
    onState: (state) => states.push(state),
    onMessage: (message) => messages.push(message),
  });
  services.push(service);
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  service.start();
  return { service, states, messages };
}

const READY = `console.log('{"event":"ready"}');`;
const wait = { timeout: 10_000 };

afterEach(async () => {
  await Promise.all(services.splice(0).map((service) => service.stop()));
});

test('sends and receives messages, and stops when asked', async () => {
  const { service, states, messages } = run(`${READY} process.stdin.pipe(process.stdout)`);
  await vi.waitFor(() => {
    expect(states).toEqual(['starting', 'ready']);
  }, wait);
  service.send({ cmd: 'বাংলা' });
  await vi.waitFor(() => {
    expect(messages).toContainEqual({ cmd: 'বাংলা' });
  }, wait);
  await service.stop();
  expect(states).toEqual(['starting', 'ready']);
});

test('stops trying after repeated crashes, and can be retried', async () => {
  const { service, states } = run(`${READY} process.exitCode = 1`);
  await vi.waitFor(() => {
    expect(states.at(-1)).toBe('failed');
  }, wait);
  expect(states.filter((state) => state === 'restarting')).toHaveLength(3);
  service.start();
  expect(states.at(-1)).toBe('starting');
});

test('reports a program that is missing', async () => {
  const { states } = run('', '/missing/program');
  await vi.waitFor(() => {
    expect(states.at(-1)).toBe('failed');
  }, wait);
});

test('ignores output that is not a message', () => {
  expect(parseMessage('warning: something')).toBeNull();
  expect(parseMessage('[1]')).toBeNull();
  expect(parseMessage('{"event":"ready"}')).toEqual({ event: 'ready' });
});
