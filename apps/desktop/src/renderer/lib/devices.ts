import type { AudioDevice } from '@shared/ipc';

const VIRTUAL = /blackhole|cable (input|output)|vb-audio|virtual|loopback|soundpush/i;
/** SoundPush also offers a device that is not a microphone for other apps. */
const NOT_A_MICROPHONE = /soundpush system audio/i;

/** Devices that can carry the corrected voice into the meeting app. */
export function virtualMicrophones(devices: AudioDevice[]): AudioDevice[] {
  return devices.filter(
    ({ direction, name }) =>
      direction === 'output' && VIRTUAL.test(name) && !NOT_A_MICROPHONE.test(name),
  );
}

/** Devices for the user's own voice and ears. A virtual one would only return MeetSync's sound. */
export function realDevices(
  devices: AudioDevice[],
  direction: AudioDevice['direction'],
): AudioDevice[] {
  return devices.filter((device) => device.direction === direction && !VIRTUAL.test(device.name));
}

/**
 * The saved choice if it is still connected. Otherwise `null` for the system's default,
 * or a real device when that default is a virtual one.
 */
export function chosenDevice(
  devices: AudioDevice[],
  direction: AudioDevice['direction'],
  saved: string,
): string | null {
  const real = realDevices(devices, direction);
  if (real.some(({ id }) => id === saved)) return saved;
  const standard = devices.find((device) => device.direction === direction && device.is_default);
  return standard && !real.includes(standard) ? (real[0]?.id ?? null) : null;
}
