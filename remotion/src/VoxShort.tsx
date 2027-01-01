import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export type WordCue = { text: string; start: number; end: number };

export type VoxShortProps = {
  durationInFrames: number;
  themeIndex: number;
  topic: string;
  hookBig: string;
  hookSmall: string;
  evidenceHeadline: string;
  evidenceHighlight: string;
  evidenceSource: string;
  cardLeftLabel: string;
  cardLeftValue: string;
  cardRightLabel: string;
  cardRightValue: string;
  chartTitle: string;
  chartSubtitle: string;
  chartLabels: string[];
  chartValues: number[];
  takeawayBig: string;
  takeawaySub: string;
  ctaSub: string;
  words: WordCue[];
};

const THEMES = [
  { name: 'Vox Parchment', paper: '#F4EFE6', ink: '#121212', dark: '#141923', accent: '#E8DF58', accent2: '#D97757', muted: '#57534E', darkText: '#F8F5EE' },
  { name: 'Economist Cream', paper: '#FBF7F0', ink: '#18181B', dark: '#1C1414', accent: '#FACC15', accent2: '#DC2626', muted: '#52525B', darkText: '#FAF7F2' },
  { name: 'Blueprint Editorial', paper: '#EEF2F7', ink: '#0F172A', dark: '#0B132B', accent: '#38BDF8', accent2: '#F97316', muted: '#475569', darkText: '#F1F5F9' },
  { name: 'WSJ Ochre', paper: '#F3ECE1', ink: '#1C1917', dark: '#1E1A16', accent: '#F59E0B', accent2: '#10B981', muted: '#57534E', darkText: '#FDF8F1' },
  { name: 'Mint Ledger', paper: '#EFF6F2', ink: '#0E1B16', dark: '#0D1F18', accent: '#34D399', accent2: '#F43F5E', muted: '#4B5E56', darkText: '#ECFDF5' },
  { name: 'Poster Brutalist', paper: '#F7F5EE', ink: '#09090B', dark: '#09090B', accent: '#FDE047', accent2: '#FB7185', muted: '#3F3F46', darkText: '#FAFAFA' },
];

const PaperTexture: React.FC<{ bg: string; dark?: boolean; frame: number }> = ({ bg, dark, frame }) => {
  const driftX = (frame * 0.4) % 40;
  const dotColor = dark ? 'rgba(255,255,255,0.06)' : 'rgba(18,18,18,0.065)';
  return (
    <AbsoluteFill style={{ backgroundColor: bg, overflow: 'hidden' }}>
      <div
        style={{
          position: 'absolute',
          inset: -60,
          backgroundImage: `radial-gradient(${dotColor} 1.5px, transparent 1.5px)`,
          backgroundSize: '28px 28px',
          transform: `translate(${driftX}px, 0px)`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: dark
            ? 'radial-gradient(circle at 30% 25%, rgba(217,119,87,0.18), transparent 55%), radial-gradient(circle at 75% 75%, rgba(232,223,88,0.12), transparent 50%)'
            : 'radial-gradient(circle at 70% 20%, rgba(232,223,88,0.22), transparent 48%), radial-gradient(circle at 20% 80%, rgba(217,119,87,0.14), transparent 52%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          boxShadow: dark ? 'inset 0 0 220px rgba(0,0,0,0.65)' : 'inset 0 0 180px rgba(90,70,40,0.22)',
        }}
      />
    </AbsoluteFill>
  );
};

const GlassBadge: React.FC<{ label: string; dotColor: string; dark?: boolean }> = ({ label, dotColor, dark }) => (
  <div
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: 12,
      padding: '12px 24px',
      borderRadius: 999,
      backgroundColor: dark ? 'rgba(255,255,255,0.10)' : 'rgba(18,18,18,0.88)',
      border: `1.5px solid ${dark ? 'rgba(255,255,255,0.18)' : 'rgba(18,18,18,0.12)'}`,
      color: '#FFFFFF',
      fontSize: 22,
      fontWeight: 700,
      letterSpacing: 2.2,
      textTransform: 'uppercase',
      boxShadow: '0 10px 30px rgba(0,0,0,0.18)',
      fontFamily: 'DejaVu Sans, Arial, sans-serif',
    }}
  >
    <span style={{ width: 12, height: 12, borderRadius: 999, backgroundColor: dotColor, display: 'inline-block' }} />
    {label}
  </div>
);

const TornPaperEdge: React.FC<{ color: string; y: number }> = ({ color, y }) => (
  <svg
    width="1080"
    height="90"
    viewBox="0 0 1080 90"
    style={{ position: 'absolute', left: 0, top: y, filter: 'drop-shadow(0px -8px 12px rgba(0,0,0,0.22))' }}
  >
    <path
      d="M0,42 L48,18 L92,46 L146,16 L198,48 L254,22 L310,44 L366,14 L424,48 L480,20 L542,46 L600,15 L658,48 L718,22 L778,44 L840,14 L898,48 L960,20 L1022,44 L1080,18 L1080,90 L0,90 Z"
      fill={color}
    />
  </svg>
);

const HighlighterText: React.FC<{
  text: string;
  highlight: string;
  progress: number;
  highlightColor: string;
  textColor: string;
}> = ({ text, highlight, progress, highlightColor, textColor }) => {
  const idx = text.toLowerCase().indexOf(highlight.toLowerCase());
  const before = idx >= 0 ? text.slice(0, idx) : text;
  const mid = idx >= 0 ? text.slice(idx, idx + highlight.length) : '';
  const after = idx >= 0 ? text.slice(idx + highlight.length) : '';
  return (
    <div style={{ fontSize: 64, lineHeight: 1.24, fontWeight: 800, color: textColor, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
      {before}
      {mid && (
        <span style={{ position: 'relative', display: 'inline-block', padding: '0 8px' }}>
          <span
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: '12%',
              bottom: '6%',
              backgroundColor: highlightColor,
              transform: `scaleX(${Math.max(0, Math.min(1, progress))}) rotate(-1deg)`,
              transformOrigin: 'left center',
              zIndex: 0,
              borderRadius: 6,
            }}
          />
          <span style={{ position: 'relative', zIndex: 1, color: '#111111' }}>{mid}</span>
        </span>
      )}
      {after}
    </div>
  );
};

export const VoxShort: React.FC<VoxShortProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme = THEMES[(props.themeIndex || 0) % THEMES.length];

  // 6 evenly proportioned visual scenes
  const s1End = Math.round(durationInFrames * 0.14);
  const s2End = Math.round(durationInFrames * 0.30);
  const s3End = Math.round(durationInFrames * 0.48);
  const s4End = Math.round(durationInFrames * 0.72);
  const s5End = Math.round(durationInFrames * 0.88);

  const inS1 = frame < s1End;
  const inS2 = frame >= s1End && frame < s2End;
  const inS3 = frame >= s2End && frame < s3End;
  const inS4 = frame >= s3End && frame < s4End;
  const inS5 = frame >= s4End && frame < s5End;
  const inS6 = frame >= s5End;

  const isDark = inS2 || inS4 || inS6;
  const currentSec = frame / fps;
  const progressPct = Math.min(100, (frame / Math.max(durationInFrames - 1, 1)) * 100);

  // Active kinetic caption chunk (3 words at a time)
  const words = props.words || [];
  let activeIdx = words.findIndex((w) => currentSec >= w.start && currentSec <= w.end + 0.1);
  if (activeIdx < 0 && words.length > 0) {
    for (let i = words.length - 1; i >= 0; i--) {
      if (currentSec >= words[i].start) {
        activeIdx = i;
        break;
      }
    }
  }
  const chunkStart = activeIdx >= 0 ? Math.floor(activeIdx / 3) * 3 : -1;
  const captionChunk = chunkStart >= 0 ? words.slice(chunkStart, chunkStart + 3) : [];

  const maxAbs = Math.max(...props.chartValues.map((v) => Math.abs(v)), 1);

  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <PaperTexture bg={isDark ? theme.dark : theme.paper} dark={isDark} frame={frame} />

      {/* TOP EDITORIAL HEADER */}
      <div
        style={{
          position: 'absolute',
          top: 72,
          left: 60,
          right: 60,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          zIndex: 20,
        }}
      >
        <GlassBadge label="MARGIN MATH" dotColor={theme.accent} dark={isDark} />
        <div
          style={{
            padding: '10px 20px',
            borderRadius: 12,
            backgroundColor: theme.accent2,
            color: '#FFFFFF',
            fontWeight: 900,
            fontSize: 20,
            letterSpacing: 1.5,
            fontFamily: 'DejaVu Sans, Arial, sans-serif',
            transform: 'rotate(2deg)',
            boxShadow: '0 8px 20px rgba(0,0,0,0.2)',
          }}
        >
          CASE STUDY
        </div>
      </div>

      {/* SCENE 1: HOOK POSTER STAMP */}
      {inS1 && (() => {
        const sp = spring({ frame, fps, config: { damping: 12, stiffness: 140 } });
        const push = interpolate(frame, [0, s1End], [1, 1.06]);
        return (
          <AbsoluteFill
            style={{
              justifyContent: 'center',
              alignItems: 'center',
              padding: 70,
              transform: `scale(${push})`,
            }}
          >
            <div
              style={{
                fontSize: 38,
                fontWeight: 800,
                letterSpacing: 4,
                color: theme.accent2,
                textTransform: 'uppercase',
                marginBottom: 18,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                opacity: interpolate(frame, [0, 12], [0, 1]),
              }}
            >
              {props.hookSmall}
            </div>
            <div
              style={{
                fontSize: 230,
                fontWeight: 900,
                lineHeight: 0.92,
                letterSpacing: -6,
                color: theme.ink,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                transform: `scale(${interpolate(sp, [0, 1], [0.55, 1])}) translateY(${interpolate(sp, [0, 1], [60, 0])}px)`,
                textShadow: '0 18px 40px rgba(0,0,0,0.14)',
              }}
            >
              {props.hookBig}
            </div>
            <div
              style={{
                marginTop: 28,
                height: 22,
                width: `${interpolate(frame, [10, 40], [0, 72], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })}%`,
                backgroundColor: theme.accent,
                borderRadius: 6,
                transform: 'rotate(-1.2deg)',
              }}
            />
            <div
              style={{
                marginTop: 40,
                padding: '18px 34px',
                backgroundColor: theme.ink,
                color: '#FFFFFF',
                fontSize: 34,
                fontWeight: 800,
                borderRadius: 14,
                transform: 'rotate(-1.5deg)',
                boxShadow: '0 16px 35px rgba(0,0,0,0.25)',
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                opacity: interpolate(frame, [14, 28], [0, 1]),
              }}
            >
              Why haven't they raised the price?
            </div>
          </AbsoluteFill>
        );
      })()}

      {/* SCENE 2: TORN-PAPER EVIDENCE & HIGHLIGHTER SWEEP */}
      {inS2 && (() => {
        const lf = frame - s1End;
        const cardSp = spring({ frame: lf, fps, config: { damping: 14, stiffness: 120 } });
        const hl = interpolate(lf, [22, 65], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
        const zoom = interpolate(lf, [0, s2End - s1End], [1, 1.05]);
        return (
          <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center', padding: 64, transform: `scale(${zoom})` }}>
            <div
              style={{
                width: '100%',
                backgroundColor: '#FAF7F0',
                borderRadius: 18,
                padding: '64px 52px',
                boxShadow: '0 30px 80px rgba(0,0,0,0.45)',
                transform: `translateY(${interpolate(cardSp, [0, 1], [120, 0])}px) rotate(-1.5deg)`,
                border: '3px solid rgba(18,18,18,0.08)',
              }}
            >
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 800,
                  letterSpacing: 3,
                  color: theme.accent2,
                  marginBottom: 28,
                  fontFamily: 'DejaVu Sans, Arial, sans-serif',
                }}
              >
                {props.evidenceSource}
              </div>
              <HighlighterText
                text={props.evidenceHeadline}
                highlight={props.evidenceHighlight}
                progress={hl}
                highlightColor={theme.accent}
                textColor="#111111"
              />
              <div
                style={{
                  marginTop: 42,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 14,
                  fontSize: 24,
                  color: '#57534E',
                  fontWeight: 700,
                  fontFamily: 'DejaVu Sans, Arial, sans-serif',
                }}
              >
                <span style={{ color: '#16A34A', fontSize: 28 }}>✓</span>
                THE MATH DOESN'T LIE
              </div>
            </div>
            <TornPaperEdge color={theme.paper} y={1830 - interpolate(lf, [0, 20], [120, 0], { extrapolateRight: 'clamp' })} />
          </AbsoluteFill>
        );
      })()}

      {/* SCENE 3: TILTED STICKER COLLAGE CARDS */}
      {inS3 && (() => {
        const lf = frame - s2End;
        const c1 = spring({ frame: lf, fps, config: { damping: 12, stiffness: 130 } });
        const c2 = spring({ frame: Math.max(0, lf - 18), fps, config: { damping: 12, stiffness: 130 } });
        const circleProg = interpolate(lf, [42, 72], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
        return (
          <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center', padding: 54 }}>
            {/* Giant background word behind cards */}
            <div
              style={{
                position: 'absolute',
                top: 280,
                fontSize: 210,
                fontWeight: 900,
                letterSpacing: -6,
                color: 'rgba(18,18,18,0.08)',
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
              }}
            >
              THE TRAP
            </div>

            <div
              style={{
                width: '88%',
                backgroundColor: '#FFFFFF',
                borderRadius: 24,
                padding: '44px 48px',
                border: '10px solid #FFFFFF',
                boxShadow: '0 24px 60px rgba(0,0,0,0.18)',
                transform: `translateX(${interpolate(c1, [0, 1], [-180, -18])}px) rotate(-4deg)`,
                marginBottom: 44,
              }}
            >
              <div style={{ fontSize: 24, fontWeight: 800, color: theme.muted, letterSpacing: 2.5, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
                {props.cardLeftLabel}
              </div>
              <div style={{ fontSize: 108, fontWeight: 900, color: theme.accent2, fontFamily: 'DejaVu Sans, Arial, sans-serif', marginTop: 8 }}>
                {props.cardLeftValue}
              </div>
            </div>

            <div
              style={{
                position: 'relative',
                width: '88%',
                backgroundColor: theme.dark,
                borderRadius: 24,
                padding: '48px 50px',
                border: `6px solid ${theme.accent}`,
                boxShadow: '0 28px 70px rgba(0,0,0,0.28)',
                transform: `translateX(${interpolate(c2, [0, 1], [180, 18])}px) rotate(3deg)`,
              }}
            >
              <div style={{ fontSize: 24, fontWeight: 800, color: theme.accent, letterSpacing: 2.5, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
                {props.cardRightLabel}
              </div>
              <div style={{ fontSize: 112, fontWeight: 900, color: '#FFFFFF', fontFamily: 'DejaVu Sans, Arial, sans-serif', marginTop: 8 }}>
                {props.cardRightValue}
              </div>
              <svg width="260" height="120" viewBox="0 0 260 120" style={{ position: 'absolute', right: 24, bottom: 26 }}>
                <ellipse
                  cx="130"
                  cy="60"
                  rx="112"
                  ry="46"
                  fill="none"
                  stroke={theme.accent2}
                  strokeWidth="8"
                  strokeDasharray="540"
                  strokeDashoffset={540 * (1 - circleProg)}
                  transform="rotate(-5 130 60)"
                />
              </svg>
            </div>
          </AbsoluteFill>
        );
      })()}

      {/* SCENE 4: SELF-DRAWING SPRING BAR CHART */}
      {inS4 && (() => {
        const lf = frame - s3End;
        const chartDur = s4End - s3End;
        return (
          <AbsoluteFill style={{ justifyContent: 'center', padding: '0 64px' }}>
            <div
              style={{
                fontSize: 28,
                fontWeight: 800,
                letterSpacing: 3,
                color: theme.accent,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                marginBottom: 10,
              }}
            >
              {props.chartTitle}
            </div>
            <div
              style={{
                fontSize: 48,
                fontWeight: 900,
                color: theme.darkText,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                marginBottom: 60,
                lineHeight: 1.15,
              }}
            >
              {props.chartSubtitle}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 36 }}>
              {props.chartLabels.map((lbl, idx) => {
                const val = Number(props.chartValues[idx] || 0);
                const barSp = spring({ frame: Math.max(0, lf - idx * 14), fps, config: { damping: 16, stiffness: 100 } });
                const widthPct = Math.max(8, (Math.abs(val) / maxAbs) * 100) * barSp;
                const displayVal = (val * barSp).toFixed(2);
                const barColor = val < 0 ? theme.accent2 : idx === props.chartLabels.length - 1 ? theme.accent : '#94A3B8';
                return (
                  <div key={lbl}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12, alignItems: 'baseline' }}>
                      <span style={{ fontSize: 32, fontWeight: 700, color: theme.darkText, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>{lbl}</span>
                      <span style={{ fontSize: 42, fontWeight: 900, color: barColor, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
                        {val < 0 ? `-$${Math.abs(Number(displayVal)).toFixed(2)}` : `$${displayVal}`}
                      </span>
                    </div>
                    <div style={{ width: '100%', height: 54, backgroundColor: 'rgba(255,255,255,0.09)', borderRadius: 12, overflow: 'hidden' }}>
                      <div style={{ width: `${widthPct}%`, height: '100%', backgroundColor: barColor, borderRadius: 12 }} />
                    </div>
                  </div>
                );
              })}
            </div>

            <div
              style={{
                marginTop: 50,
                fontSize: 22,
                color: 'rgba(255,255,255,0.55)',
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                opacity: interpolate(lf, [0, chartDur * 0.4], [0, 1]),
              }}
            >
              Estimated figures · Educational breakdown only
            </div>
          </AbsoluteFill>
        );
      })()}

      {/* SCENE 5: FOCUS-LENS TAKEAWAY */}
      {inS5 && (() => {
        const lf = frame - s4End;
        const sp = spring({ frame: lf, fps, config: { damping: 14, stiffness: 120 } });
        const push = interpolate(lf, [0, s5End - s4End], [0.97, 1.04]);
        return (
          <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center', padding: 64, transform: `scale(${push})` }}>
            <GlassBadge label="VERIFIED MECHANISM ✓" dotColor="#22C55E" dark={false} />
            <div
              style={{
                marginTop: 44,
                fontSize: 128,
                fontWeight: 900,
                letterSpacing: -3,
                color: theme.ink,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
                textAlign: 'center',
                transform: `scale(${interpolate(sp, [0, 1], [0.8, 1])})`,
              }}
            >
              {props.takeawayBig}
            </div>
            <div
              style={{
                width: '76%',
                height: 18,
                backgroundColor: theme.accent,
                borderRadius: 6,
                marginTop: 8,
                transform: `scaleX(${interpolate(lf, [12, 36], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })}) rotate(-1deg)`,
              }}
            />
            <div
              style={{
                marginTop: 44,
                padding: '36px 42px',
                backgroundColor: '#FFFFFF',
                borderRadius: 20,
                fontSize: 44,
                lineHeight: 1.32,
                fontWeight: 800,
                color: theme.ink,
                textAlign: 'center',
                boxShadow: '0 24px 60px rgba(0,0,0,0.14)',
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
              }}
            >
              {props.takeawaySub}
            </div>
          </AbsoluteFill>
        );
      })()}

      {/* SCENE 6: BOLD POSTER CTA */}
      {inS6 && (() => {
        const lf = frame - s5End;
        const sp = spring({ frame: lf, fps, config: { damping: 12, stiffness: 150 } });
        return (
          <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center', padding: 70 }}>
            <div
              style={{
                padding: '16px 36px',
                backgroundColor: theme.accent,
                color: '#111111',
                fontSize: 28,
                fontWeight: 900,
                letterSpacing: 3,
                borderRadius: 10,
                transform: `scale(${interpolate(sp, [0, 1], [0.7, 1])}) rotate(-2deg)`,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
              }}
            >
              FOLLOW FOR MORE
            </div>
            <div
              style={{
                marginTop: 32,
                fontSize: 122,
                fontWeight: 900,
                letterSpacing: -4,
                color: '#FFFFFF',
                textAlign: 'center',
                lineHeight: 0.98,
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
              }}
            >
              MARGIN
              <br />
              MATH
            </div>
            <div
              style={{
                marginTop: 34,
                fontSize: 38,
                fontWeight: 600,
                color: 'rgba(255,255,255,0.82)',
                textAlign: 'center',
                fontFamily: 'DejaVu Sans, Arial, sans-serif',
              }}
            >
              {props.ctaSub}
            </div>
          </AbsoluteFill>
        );
      })()}

      {/* BOTTOM KINETIC WORD-BY-WORD CAPTIONS */}
      {captionChunk.length > 0 && (
        <div
          style={{
            position: 'absolute',
            left: 56,
            right: 56,
            bottom: 196,
            display: 'flex',
            justifyContent: 'center',
            flexWrap: 'wrap',
            gap: 14,
            zIndex: 30,
          }}
        >
          {captionChunk.map((w, i) => {
            const globalIdx = chunkStart + i;
            const isActive = globalIdx === activeIdx;
            return (
              <span
                key={`${globalIdx}-${w.text}`}
                style={{
                  padding: '8px 18px',
                  borderRadius: 12,
                  backgroundColor: isActive ? theme.accent : 'rgba(12,12,16,0.82)',
                  color: isActive ? '#111111' : '#FFFFFF',
                  fontSize: 48,
                  fontWeight: 900,
                  textTransform: 'uppercase',
                  fontFamily: 'DejaVu Sans, Arial, sans-serif',
                  boxShadow: '0 8px 24px rgba(0,0,0,0.32)',
                  transform: isActive ? 'scale(1.08)' : 'scale(1)',
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      )}

      {/* BOTTOM NLE TIMELINE PROGRESS BAR */}
      <div
        style={{
          position: 'absolute',
          left: 56,
          right: 56,
          bottom: 84,
          height: 52,
          borderRadius: 14,
          backgroundColor: 'rgba(12,16,24,0.86)',
          border: '1.5px solid rgba(255,255,255,0.16)',
          display: 'flex',
          alignItems: 'center',
          padding: '0 20px',
          gap: 16,
          zIndex: 30,
        }}
      >
        <span style={{ color: theme.accent, fontSize: 18, fontWeight: 900, letterSpacing: 1.5, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
          MM
        </span>
        <div style={{ flex: 1, height: 10, borderRadius: 99, backgroundColor: 'rgba(255,255,255,0.18)', overflow: 'hidden' }}>
          <div style={{ width: `${progressPct}%`, height: '100%', backgroundColor: theme.accent, borderRadius: 99 }} />
        </div>
        <span style={{ color: '#FFFFFF', fontSize: 18, fontWeight: 700, fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
          {Math.floor(currentSec)}s
        </span>
      </div>
    </AbsoluteFill>
  );
};
