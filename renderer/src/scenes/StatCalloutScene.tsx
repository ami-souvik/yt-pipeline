import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { Scene } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY, THEME } from "../theme";
import { useKenBurnsStyle } from "../components/SceneShell";

interface StatCalloutSceneProps {
  scene: Scene;
}

/**
 * Bold animated metric callout card alongside framed editorial illustration.
 */
export const StatCalloutScene: React.FC<StatCalloutSceneProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kbStyle = useKenBurnsStyle(scene.motion);

  const cardIn = spring({ frame, fps, config: SPRING_SNAPPY });
  const badgePop = spring({ frame: Math.max(0, frame - 6), fps, config: SPRING_BOUNCY });

  const rawValue = scene.overlay_data?.stat_value ?? "100%";
  const statLabel = scene.overlay_data?.stat_label ?? "Key Milestone";
  const subtext = scene.overlay_data?.subtext ?? "";

  // Animate numeric prefix/value smoothly if it contains digits (e.g. "70M", "#1", "1998")
  const match = rawValue.match(/^([^0-9]*)([0-9]+(?:\.[0-9]+)?)(.*)$/);
  let displayValue = rawValue;
  if (match) {
    const [, prefix, numStr, suffix] = match;
    const targetNum = parseFloat(numStr);
    const hasDecimal = numStr.includes(".");
    const progress = interpolate(frame, [2, 26], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const currentNum = targetNum * progress;
    const formatted = hasDecimal
      ? currentNum.toFixed(1)
      : Math.max(1, Math.round(currentNum)).toString();
    displayValue = frame < 2 ? `${prefix}0${suffix}` : `${prefix}${formatted}${suffix}`;
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.cream,
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        padding: "102px 64px 168px 64px",
        gap: 44,
      }}
    >
      {/* Left: Framed editorial artwork */}
      <div
        style={{
          flex: 1.25,
          height: "100%",
          borderRadius: 24,
          overflow: "hidden",
          border: THEME.border.ink,
          boxShadow: THEME.shadow.hardLg,
          backgroundColor: THEME.colors.paper,
        }}
      >
        {scene.image_path ? (
          <Img
            src={staticFile(scene.image_path)}
            style={{ width: "100%", height: "100%", objectFit: "cover", ...kbStyle }}
          />
        ) : null}
      </div>

      {/* Right: High-contrast metric card */}
      <div
        style={{
          flex: 0.78,
          backgroundColor: THEME.colors.terracotta,
          color: THEME.colors.white,
          border: THEME.border.inkThick,
          boxShadow: THEME.shadow.hardLg,
          borderRadius: 28,
          padding: "48px 44px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          transform: `translateY(${interpolate(cardIn, [0, 1], [60, 0])}px)`,
          opacity: interpolate(cardIn, [0, 0.3], [0, 1], { extrapolateRight: "clamp" }),
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            backgroundColor: THEME.colors.mustard,
            color: THEME.colors.ink,
            fontFamily: THEME.fonts.display,
            fontSize: 16,
            fontWeight: 900,
            letterSpacing: "0.14em",
            textTransform: "uppercase",
            padding: "8px 18px",
            borderRadius: 999,
            border: THEME.border.inkThin,
            marginBottom: 24,
          }}
        >
          BY THE NUMBERS
        </div>
        <div
          style={{
            fontFamily: THEME.fonts.display,
            fontSize: 138,
            fontWeight: 900,
            lineHeight: 0.96,
            letterSpacing: "-0.04em",
            transform: `scale(${interpolate(badgePop, [0, 1], [0.75, 1])})`,
            transformOrigin: "left center",
          }}
        >
          {displayValue}
        </div>
        <div
          style={{
            marginTop: 22,
            fontFamily: THEME.fonts.display,
            fontSize: 38,
            fontWeight: 900,
            lineHeight: 1.15,
            color: THEME.colors.cream,
          }}
        >
          {statLabel}
        </div>
        {subtext && (
          <div
            style={{
              marginTop: 14,
              fontFamily: THEME.fonts.display,
              fontSize: 22,
              fontWeight: 600,
              color: "rgba(255, 253, 248, 0.9)",
              borderTop: "2px solid rgba(255, 253, 248, 0.35)",
              paddingTop: 14,
            }}
          >
            {subtext}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
