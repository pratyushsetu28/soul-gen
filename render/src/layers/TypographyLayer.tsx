import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { useTheme, useRole } from "../theme/ThemeProvider";
import { TYPO_PRIMITIVES } from "../lib/primitives";
import type { ColorRole } from "../theme/types";

const SIZES: Record<string, number> = { sm: 44, md: 62, lg: 88, xl: 124 };

/** Thousands separators. A seven-digit number without them is a digit-counting
 * exercise, which is the opposite of what a big-number reveal is for. */
function fmtCount(v: number, decimals: number): string {
  return v.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export const TypographyLayer: React.FC<{
  elements: any[]; sceneStart: number; sceneDur: number;
}> = ({ elements, sceneStart, sceneDur }) => {
  const typo = elements.filter((e) => TYPO_PRIMITIVES.has(e.params.kind));
  if (!typo.length) return null;
  return (
    <AbsoluteFill>
      {typo.map((el, i) =>
        el.params.kind === "counter" ? (
          <Counter key={i} p={el.params} role={el.role} sceneStart={sceneStart} sceneDur={sceneDur} />
        ) : (
          <Kinetic key={i} p={el.params} role={el.role} sceneStart={sceneStart} />
        ),
      )}
    </AbsoluteFill>
  );
};

/** A number that ticks up. Numeric payoffs must be *seen*, not narrated past. */
const Counter: React.FC<{ p: any; role: ColorRole; sceneStart: number; sceneDur: number }> = ({
  p, role, sceneStart, sceneDur,
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tok = useRole(role);
  const t = f / fps - sceneStart;
  const dur = Math.min(1.4, sceneDur * 0.5);
  const e = interpolate(t, [0.15, 0.15 + dur], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  if (e <= 0) return null;
  const eased = 1 - Math.pow(1 - e, 3);
  const val = p.from + (p.to - p.from) * eased;
  const fnt = theme.skin.type.mono;
  return (
    <div style={{
      position: "absolute", left: p.x, top: p.y, transform: "translate(-50%,-50%)",
      textAlign: "center", color: tok.label,
      fontFamily: `${fnt.family}, ui-monospace, monospace`, fontWeight: 700,
    }}>
      <div style={{ fontSize: 150, lineHeight: 1 }}>
        {p.prefix ?? ""}{fmtCount(val, p.decimals ?? 0)}{p.suffix ?? ""}
      </div>
      {p.label ? (
        <div style={{
          fontSize: 30, marginTop: 12, opacity: 0.8,
          fontFamily: `${theme.skin.type.body.family}, ui-sans-serif`,
        }}>{p.label}</div>
      ) : null}
    </div>
  );
};

/** One word, one motion verb. Deliberate on-screen headline text. */
const Kinetic: React.FC<{ p: any; role: ColorRole; sceneStart: number }> = ({
  p, role, sceneStart,
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const tok = useRole(role);
  const words: string[] = p.text.split(/\s+/);
  const fnt = theme.skin.type.display;
  const size = SIZES[p.size ?? "lg"] * fnt.sizeScale;

  return (
    <div style={{
      position: "absolute", left: p.x, top: p.y, transform: "translate(-50%,-50%)",
      width: 900, textAlign: "center",
      display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 18px",
    }}>
      {words.map((w, i) => {
        const delay = sceneStart * fps + i * 3.5;
        const s = spring({ frame: f - delay, fps, config: { damping: 200 }, durationInFrames: 18 });
        const style: React.CSSProperties = {
          color: tok.label, fontFamily: `${fnt.family}, ui-sans-serif`,
          fontWeight: fnt.weight, fontSize: size, lineHeight: 1.08,
          display: "inline-block", opacity: s,
        };
        if (p.motion === "riseIn") style.transform = `translateY(${(1 - s) * 46}px)`;
        else if (p.motion === "snapIn") style.transform = `scale(${0.72 + s * 0.28})`;
        else if (p.motion === "scaleShout") style.transform = `scale(${0.5 + s * 0.5})`;
        else if (p.motion === "typeOn") style.opacity = s > 0.4 ? 1 : 0;
        return (
          <span key={i} style={style}>
            {w}
            {p.motion === "drawUnderline" ? (
              <span style={{
                display: "block", height: 6, background: tok.ink, borderRadius: 3,
                width: `${s * 100}%`, marginTop: 4,
              }} />
            ) : null}
          </span>
        );
      })}
    </div>
  );
};
