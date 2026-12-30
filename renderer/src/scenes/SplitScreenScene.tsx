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

interface SplitScreenSceneProps {
  scene: Scene;
}

/**
 * Side-by-side editorial comparison cards with animated center divider and labels.
 */
export const SplitScreenScene: React.FC<SplitScreenSceneProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kbStyle = useKenBurnsStyle(scene.motion);

  const leftSlide = spring({ frame, fps, config: SPRING_SNAPPY });
  const rightSlide = spring({ frame: Math.max(0, frame - 6), fps, config: SPRING_SNAPPY });
  const vsPop = spring({ frame: Math.max(0, frame - 10), fps, config: SPRING_BOUNCY });

  const leftLabel = scene.overlay_data?.left_label ?? "BEFORE";
  const rightLabel = scene.overlay_data?.right_label ?? "AFTER";
  const leftDetail = scene.overlay_data?.left_detail ?? "";
  const rightDetail = scene.overlay_data?.right_detail ?? "";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.paper,
        display: "flex",
        flexDirection: "column",
        padding: "100px 64px 168px 64px",
        gap: 28,
      }}
    >
      {/* Top framed illustration banner */}
      <div
        style={{
          flex: 1.15,
          borderRadius: 20,
          overflow: "hidden",
          border: THEME.border.ink,
          boxShadow: THEME.shadow.hard,
          backgroundColor: THEME.colors.cream,
        }}
      >
        {scene.image_path ? (
          <Img
            src={staticFile(scene.image_path)}
            style={{ width: "100%", height: "100%", objectFit: "cover", ...kbStyle }}
          />
        ) : null}
      </div>

      {/* Side-by-side comparison cards */}
      <div
        style={{
          flex: 0.72,
          display: "flex",
          gap: 32,
          position: "relative",
          alignItems: "stretch",
        }}
      >
        {/* Left card */}
        <div
          style={{
            flex: 1,
            backgroundColor: THEME.colors.slate,
            color: THEME.colors.white,
            border: THEME.border.ink,
            boxShadow: THEME.shadow.hard,
            borderRadius: 20,
            padding: "28px 36px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            transform: `translateX(${interpolate(leftSlide, [0, 1], [-60, 0])}px)`,
            opacity: interpolate(leftSlide, [0, 0.35], [0, 1], { extrapolateRight: "clamp" }),
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 18,
              fontWeight: 800,
              letterSpacing: "0.14em",
              color: THEME.colors.mustard,
              marginBottom: 8,
            }}
          >
            {leftLabel}
          </div>
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 34,
              fontWeight: 900,
              lineHeight: 1.15,
            }}
          >
            {leftDetail || "Legacy Approach"}
          </div>
        </div>

        {/* Center VS divider badge */}
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: "50%",
            transform: `translate(-50%, -50%) scale(${vsPop})`,
            width: 78,
            height: 78,
            borderRadius: "50%",
            backgroundColor: THEME.colors.mustard,
            border: THEME.border.ink,
            boxShadow: THEME.shadow.hardSm,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: THEME.fonts.display,
            fontWeight: 900,
            fontSize: 26,
            color: THEME.colors.ink,
            zIndex: 10,
          }}
        >
          VS
        </div>

        {/* Right card */}
        <div
          style={{
            flex: 1,
            backgroundColor: THEME.colors.teal,
            color: THEME.colors.white,
            border: THEME.border.ink,
            boxShadow: THEME.shadow.hard,
            borderRadius: 20,
            padding: "28px 36px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "flex-end",
            textAlign: "right",
            transform: `translateX(${interpolate(rightSlide, [0, 1], [60, 0])}px)`,
            opacity: interpolate(rightSlide, [0, 0.35], [0, 1], { extrapolateRight: "clamp" }),
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 18,
              fontWeight: 800,
              letterSpacing: "0.14em",
              color: THEME.colors.cream,
              marginBottom: 8,
            }}
          >
            {rightLabel}
          </div>
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 34,
              fontWeight: 900,
              lineHeight: 1.15,
            }}
          >
            {rightDetail || "The Turning Point"}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
