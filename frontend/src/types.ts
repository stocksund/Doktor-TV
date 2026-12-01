export type Effect = 'original' | 'disco' | 'retro' | 'mono' | 'night' | 'dream' | 'comic';
export type Frame = 'none' | 'graduation' | 'disco' | 'lab';
export interface Settings {
  graduate: string;
  subtitle: string;
  show_identity: boolean;
  caption: string;
  effect: Effect;
  frame: Frame;
  doctor_enabled: boolean;
  hide_blink_logo: boolean;
  logo_width: number;
  logo_height: number;
  auto_photo_enabled: boolean;
  auto_photo_minutes: number;
  photo_mode: 'original' | 'effects';
}
export interface Moment {
  id: string;
  created: string;
  name: string;
  ext: string;
  source: 'demo' | 'blink';
  mode?: 'original' | 'effects';
}
export interface PartyState {
  doctor: {
    available: boolean;
    enabled: boolean;
    error: string | null;
    model: string;
    label: string;
  };
  settings: Settings;
  source: 'demo' | 'blink';
  demo_playing: boolean;
  started: number | null;
  server_time: number;
  challenge: { title: string; description: string; duration: string } | null;
  challenge_end: number | null;
  camera: {
    auth: 'disconnected' | 'connecting' | 'two_factor' | 'connected';
    status: 'stopped' | 'connecting' | 'reconnecting' | 'live' | 'error';
    message: string;
    retry_at?: number | null;
    last_error?: string | null;
    remembered?: boolean;
    remember_error?: string | null;
    audio?: {
      status: 'idle' | 'connecting' | 'playing' | 'ended' | 'unavailable' | 'error';
      message: string | null;
      generation: number;
      listeners: number;
    };
    selected: string | null;
    cameras: { name: string; type: string; battery: string | null; online: boolean }[];
  };
  moments: Moment[];
  party_effect: {
    kind: 'applause' | 'stamp' | 'headline';
    at: number;
    ends_at: number;
    text: string;
  } | null;
  photobooth: {
    ends_at: number | null;
    error: string | null;
    flash_at: number | null;
    capturing?: boolean;
  } | null;
  confetti_at?: number | null;
  auto_photo: { next_at: number | null; last_at: number | null; message: string | null } | null;
}
export type Action = (path: string, body?: unknown, method?: string) => Promise<unknown>;
export type Run = (key: string, task: () => Promise<unknown>, message?: string) => Promise<void>;
