import type { PartyState } from '../types';

const emoji = ['🎓', '👏', '🎉', '🥳', '🪩', '✨'];

export function PartyOverlay({
  state,
  now,
  snapshot = false,
}: {
  state: PartyState;
  now: number;
  snapshot?: boolean;
}) {
  const effect = state.party_effect;
  const active = effect && effect.ends_at > now;
  const photo = state.photobooth;
  const remaining = photo?.ends_at ? Math.ceil(photo.ends_at - now) : null;
  return (
    <div className="party-overlay" aria-live="polite">
      {active && effect.kind === 'applause' && (
        <div
          key={effect.at}
          className="emoji-rain"
          data-party-overlay="applause"
          aria-label="Emoji-Regen"
        >
          {Array.from({ length: 24 }, (_, i) => (
            <span
              key={i}
              aria-hidden="true"
              style={{
                left: `${(i * 37 + 5) % 100}%`,
                animationDelay: `${(i % 8) * 0.16}s`,
                animationDuration: `${3.4 + (i % 4) * 0.35}s`,
              }}
            >
              {emoji[i % emoji.length]}
            </span>
          ))}
        </div>
      )}
      {active && effect.kind === 'stamp' && (
        <div key={effect.at} className="passed-stamp" data-party-overlay="stamp">
          <span>AKADEMISCH GEPRÜFT</span>
          <strong>BESTANDEN!</strong>
          <small>Feiern ausdrücklich empfohlen</small>
        </div>
      )}
      {active && effect.kind === 'headline' && (
        <div key={effect.at} className="party-headline" data-party-overlay="headline">
          <span>EILMELDUNG AUS DER HUTREDAKTION</span>
          <strong>{effect.text}</strong>
        </div>
      )}
      {!snapshot && (photo?.capturing || (remaining !== null && remaining >= 0)) && (
        <div className="photo-countdown" id="photo-countdown">
          <span>ALLE MAL AKADEMISCH LÄCHELN</span>
          <strong>{remaining !== null && remaining > 0 ? remaining : '📸'}</strong>
          {photo?.capturing && <span>Foto wird gespeichert …</span>}
        </div>
      )}
      {!snapshot && photo?.flash_at && now >= photo.flash_at && now - photo.flash_at < 1 && (
        <div key={photo.flash_at} className="photo-flash" aria-label="Foto aufgenommen" />
      )}
    </div>
  );
}
