import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { MotionType } from "../types";
import { THEME } from "../theme";

export function useKenBurnsStyle(motion: MotionType): React.CSSProperties {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const safeDuration = Math.max(2, durationInFrames);

  let scale = 1.04;
  let tx = 0;
  let ty = 0;

  if (motion === "zoom_in") {
    scale = interpolate(frame, [0, safeDuration], [1.0, 1.09], {
      extrapolateRight: "clamp",
    });
  } else if (motion === "zoom_out") {
    scale = interpolate(frame, [0, safeDuration], [1.1, 1.01], {
      extrapolateRight: "clamp",
    });
  } else if (motion === "pan_left") {
    scale = 1.08;
    tx = interpolate(frame, [0, safeDuration], [24, -24], {
      extrapolateRight: "clamp",
    });
  } else if (motion === "pan_right") {
    scale = 1.08;
    tx = interpolate(frame, [0, safeDuration], [-24, 24], {
      extrapolateRight: "clamp",
    });
  }

  return {
    transform: `scale(${scale}) translate(${tx}px, ${ty}px)`,
    transformOrigin: "center center",
  };
}

interface ChapterPillProps {
  chapterNumber: number;
  title: string;
}

export const ChapterPill: React.FC<ChapterPillProps> = ({
  chapterNumber,
  title,
}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 8], [0, 1], {
    extrapolateRight: "clamp",
  });
  const translateY = interpolate(frame, [0, 10], [-14, 0], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 34,
        left: 42,
        display: "flex",
        alignItems: "center",
        gap: 12,
        backgroundColor: THEME.colors.white,
        border: THEME.border.inkThin,
        boxShadow: THEME.shadow.hardSm,
        borderRadius: 999,
        padding: "8px 22px 8px 10px",
        opacity,
        transform: `translateY(${translateY}px)`,
        zIndex: 20,
      }}
    >
      <div
        style={{
          width: 30,
          height: 30,
          borderRadius: "50%",
          backgroundColor: THEME.colors.terracotta,
          color: THEME.colors.white,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: THEME.fonts.display,
          fontWeight: 900,
          fontSize: 15,
          border: "2px solid #1F242D",
        }}
      >
        {chapterNumber}
      </div>
      <span
        style={{
          fontFamily: THEME.fonts.display,
          fontSize: 18,
          fontWeight: 800,
          color: THEME.colors.ink,
          letterSpacing: "0.04em",
          textTransform: "uppercase",
        }}
      >
        {title}
      </span>
    </div>
  );
};
