import React from "react";
import { AbsoluteFill } from "remotion";

/**
 * Subtle editorial paper grain + faint outer print-frame border.
 */
export const PaperGrainOverlay: React.FC = () => {
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg
        width="100%"
        height="100%"
        style={{ position: "absolute", inset: 0, opacity: 0.055, mixBlendMode: "multiply" }}
      >
        <filter id="editorial-grain">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.72"
            numOctaves="2"
            stitchTiles="stitch"
          />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#editorial-grain)" />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          boxShadow: "inset 0 0 110px rgba(31, 36, 45, 0.14)",
        }}
      />
    </AbsoluteFill>
  );
};
