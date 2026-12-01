import { useCallback, useEffect, useRef, useState } from 'react';
import type { PartyState, Settings, Run } from '../types';

export function useParty() {
  const [state, setState] = useState<PartyState | null>(null);
  const [connected, setConnected] = useState(false);
  const [pending, setPending] = useState<Set<string>>(new Set());
  const [notice, setNotice] = useState<{ message: string; error: boolean } | null>(null);
  const current = useRef(state);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const pendingRef = useRef(new Set<string>());
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const offset = useRef(0);

  const notify = useCallback((message: string, error = false) => {
    setNotice({ message, error });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setNotice(null), error ? 6500 : 3200);
  }, []);

  const apply = useCallback((value: PartyState) => {
    current.current = value;
    offset.current = value.server_time - Date.now() / 1000;
    setState(value);
  }, []);

  useEffect(() => {
    const abort = new AbortController();
    let receivedEvent = false;
    fetch('/api/state', { signal: abort.signal })
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then((value) => {
        if (!receivedEvent) apply(value);
      })
      .catch((error) => {
        if (error.name !== 'AbortError')
          notify('Lokaler Server nicht erreichbar. Start-MartinSnap.ps1 ausführen.', true);
      });
    const events = new EventSource('/api/events');
    events.addEventListener('state', (event) => {
      try {
        const value = JSON.parse(event.data) as PartyState;
        receivedEvent = true;
        apply(value);
        setConnected(true);
      } catch {
        notify('Der Server hat eine ungültige Antwort gesendet.', true);
      }
    });
    events.addEventListener('confetti', (event) => {
      try {
        const { at } = JSON.parse(event.data);
        if (Math.abs(Date.now() / 1000 + offset.current - at) < 10) {
          window.dispatchEvent(new CustomEvent('martinsnap:confetti', { detail: { at } }));
        }
      } catch {
        /* A malformed effect event must not interrupt the stream. */
      }
    });
    events.onerror = () => setConnected(false);
    return () => {
      abort.abort();
      events.close();
      clearTimeout(timer.current);
    };
  }, [apply, notify]);

  const action = useCallback(
    async (path: string, body: unknown = {}, method = 'POST') => {
      const response = await fetch(`/api/${path}`, {
        method,
        headers: { 'Content-Type': 'application/json', 'X-Hutcam-Control': '1' },
        body: JSON.stringify(body),
      });
      const value = await response.json();
      if (!response.ok)
        throw new Error(typeof value.detail === 'string' ? value.detail : 'Bitte Eingaben prüfen.');
      if (value.settings) apply(value);
      return value;
    },
    [apply],
  );

  const saveSettings = useCallback(
    (patch: Partial<Settings>) => {
      const operation = queue.current.then(() => {
        if (!current.current) throw new Error('Noch keine Verbindung zur Regie.');
        return action('settings', patch, 'PATCH');
      });
      queue.current = operation.catch(() => {});
      return operation;
    },
    [action],
  );

  const run: Run = useCallback(
    async (key, task, message) => {
      if (pendingRef.current.has(key)) return;
      pendingRef.current.add(key);
      setPending(new Set(pendingRef.current));
      try {
        await task();
        if (message) notify(message);
      } catch (error) {
        notify(error instanceof Error ? error.message : 'Aktion fehlgeschlagen.', true);
      } finally {
        pendingRef.current.delete(key);
        setPending(new Set(pendingRef.current));
      }
    },
    [notify],
  );

  const dismiss = useCallback(() => {
    clearTimeout(timer.current);
    setNotice(null);
  }, []);
  return { state, connected, pending, action, saveSettings, run, notice, notify, dismiss, offset };
}

export function useClock(offset: React.RefObject<number>) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() / 1000), 500);
    return () => clearInterval(timer);
  }, []);
  return now + offset.current;
}

export function timecode(seconds: number) {
  const value = Math.max(0, Math.floor(seconds));
  return [Math.floor(value / 3600), Math.floor(value / 60) % 60, value % 60]
    .map((part) => String(part).padStart(2, '0'))
    .join(':');
}
