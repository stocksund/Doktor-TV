import {
  Atom,
  FlaskConical,
  GraduationCap,
  Music2,
  PartyPopper,
  Sparkles,
  Star,
} from 'lucide-react';
import type { Frame } from '../types';

export const FRAMES: { value: Frame; label: string }[] = [
  { value: 'none', label: 'Ohne Rahmen' },
  { value: 'graduation', label: 'Doktorparty' },
  { value: 'disco', label: 'Disco' },
  { value: 'lab', label: 'Verrücktes Labor' },
];

const motifs = {
  graduation: [GraduationCap, Sparkles, PartyPopper],
  disco: [Music2, Star, Sparkles],
  lab: [FlaskConical, Atom, Sparkles],
};

export function SideFrame({ variant }: { variant: Frame }) {
  if (!variant || variant === 'none') return null;
  return (
    <div className={`side-frame frame-${variant}`} data-frame={variant} aria-hidden="true">
      <div className="frame-edge frame-edge-left" />
      <div className="frame-edge frame-edge-right" />
      {(['left', 'right'] as const).map((side) => (
        <div className={`frame-motifs frame-motifs-${side}`} key={side}>
          {motifs[variant].map((Icon, index) => (
            <span className={`frame-sticker sticker-${index}`} key={index}>
              <Icon strokeWidth={1.6} />
              <i />
              <i />
              <i />
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}
