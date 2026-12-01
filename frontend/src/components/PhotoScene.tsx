import { useEffect, useState } from 'react';
import { Stage } from './Stage';
import type { PartyState } from '../types';

declare global {
  interface Window {
    __photoReady?: boolean;
  }
}

// Used only by the local renderer; it never opens a camera, SSE connection, or audio player.
export function PhotoScene() {
  const [state, setState] = useState<PartyState | null>(null);
  useEffect(() => {
    void fetch('/snapshot.json')
      .then((response) => {
        if (!response.ok) throw new Error('Photo scene unavailable');
        return response.json();
      })
      .then(setState)
      .catch(() => {
        /* Renderer reports a clear error if readiness is absent. */
      });
  }, []);
  useEffect(() => {
    if (!state) return;
    let active = true;
    async function prepare() {
      await document.fonts.ready;
      await Promise.all(
        [...document.querySelectorAll<HTMLImageElement>('#stage img')].map((image) =>
          image.decode(),
        ),
      );
      await new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      );
      // Capture animation progress at exposure time, regardless of browser startup time.
      const effectElapsed = Math.max(
        0,
        (state!.server_time - (state!.party_effect?.at ?? state!.server_time)) * 1000,
      );
      document.getAnimations().forEach((animation) => {
        animation.pause();
        animation.currentTime = effectElapsed;
      });
      if (active) window.__photoReady = true;
    }
    void prepare();
    return () => {
      active = false;
      window.__photoReady = false;
    };
  }, [state]);
  if (!state) return null;
  return (
    <Stage
      state={state}
      projector
      now={state.server_time}
      snapshotImage="/snapshot-frame.jpg"
      onSetup={() => {}}
      onHelp={() => {}}
      onExit={() => {}}
    />
  );
}
