import { expect, test } from 'vitest';
import { chosenDevice, realDevices, virtualMicrophones } from '@/lib/devices';
import type { AudioDevice } from '@shared/ipc';

const device = (
  name: string,
  direction: AudioDevice['direction'],
  is_default = false,
): AudioDevice => ({ id: name, name, direction, is_default });

const mac = [
  device('MacBook Air Microphone', 'input', true),
  device('SoundPush Microphone', 'input'),
  device('SoundPush System Audio', 'input'),
  device('MacBook Air Speakers', 'output', true),
  device('SoundPush Microphone', 'output'),
  device('SoundPush System Audio', 'output'),
];
const windows = [
  device('CABLE Output (VB-Audio Virtual Cable)', 'input', true),
  device('Microphone (Realtek Audio)', 'input'),
  device('CABLE Input (VB-Audio Virtual Cable)', 'output'),
  device('Headphones (Realtek Audio)', 'output', true),
];

const names = (devices: AudioDevice[]) => devices.map(({ name }) => name);

test('never offers a virtual microphone for the user', () => {
  expect(names(realDevices(mac, 'input'))).toEqual(['MacBook Air Microphone']);
  expect(names(realDevices(windows, 'input'))).toEqual(['Microphone (Realtek Audio)']);
  expect(names(virtualMicrophones(mac))).toEqual(['SoundPush Microphone']);
  expect(names(virtualMicrophones(windows))).toEqual(['CABLE Input (VB-Audio Virtual Cable)']);
});

test('replaces a choice that cannot work', () => {
  // Chosen by mistake, or no longer connected: the default is right.
  expect(chosenDevice(mac, 'input', 'SoundPush Microphone')).toBeNull();
  expect(chosenDevice(mac, 'output', 'AirPods')).toBeNull();
  expect(chosenDevice(mac, 'input', 'MacBook Air Microphone')).toBe('MacBook Air Microphone');
  // The default itself is virtual.
  expect(chosenDevice(windows, 'input', '')).toBe('Microphone (Realtek Audio)');
});
