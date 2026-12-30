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
import { SPRING_BOUNCY, THEME } from "../theme";
import { useKenBurnsStyle } from "../components/SceneShell";

interface QuoteBubbleSceneProps {
  scene: Scene;
}

/**
 * Editorial speech bubble popping in with spring physics beside the portrait illustration.
 */
export const QuoteBubbleScene: React.FC<QuoteBubbleSceneProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kbStyle = useKenBurnsStyle(scene.motion);

  const bubblePop = spring({ frame: Math.max(0, frame - 4), fps, config: SPRING_BOUNCY });

  const speaker = scene.overlay_data?.speaker ?? "VOICE OF HISTORY";
  const quote = scene.overlay_data?.quote ?? scene.narration_text;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.cream,
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        padding: "102px 68px 172px 68px",
        gap: 48,
      }}
    >
      {/* Left: Framed circular/rounded portrait */}
      <div
        style={{
          flex: 0.9,
          height: "100%",
          borderRadius: 28,
          overflow: "hidden",
          border: THEME.border.inkThick,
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

      {/* Right: Comic/editorial speech bubble */}
      <div
        style={{
          flex: 1.15,
          position: "relative",
          transform: `scale(${interpolate(bubblePop, [0, 1], [0.82, 1])}) translateY(${interpolate(
            bubblePop,
            [0, 1],
            [24, 0]
          )}px)`,
          opacity: interpolate(bubblePop, [0, 0.25], [0, 1], { extrapolateRight: "clamp" }),
          transformOrigin: "left center",
        }}
      >
        {/* Speech bubble pointer tail */}
        <div
          style={{
            position: "absolute",
            left: -24,
            top: "44%",
            width: 44,
            height: 44,
            backgroundColor: THEME.colors.white,
            borderLeft: THEME.border.inkThick,
            borderBottom: THEME.border.inkThick,
            transform: "rotate(45deg)",
            zIndex: 1,
          }}
        />

        <div
          style={{
            position: "relative",
            zIndex: 2,
            backgroundColor: THEME.colors.white,
            border: THEME.border.inkThick,
            boxShadow: THEME.shadow.hardLg,
            borderRadius: 32,
            padding: "48px 54px",
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 108,
              lineHeight: 0.55,
              color: THEME.colors.terracotta,
              fontWeight: 900,
              marginBottom: 18,
            }}
          >
            “
          </div>
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 39,
              lineHeight: 1.32,
              fontWeight: 700,
              fontStyle: "italic",
              color: THEME.colors.ink,
            }}
          >
            {quote}
          </div>
          <div
            style={{
              marginTop: 30,
              display: "inline-flex",
              alignItems: "center",
              gap: 12,
              backgroundColor: THEME.colors.mustard,
              border: THEME.border.inkThin,
              borderRadius: 999,
              padding: "8px 22px",
              fontFamily: THEME.fonts.display,
              fontSize: 18,
              fontWeight: 900,
              letterSpacing: "0.08em",
              color: THEME.colors.ink,
            }}
          >
            — {speaker}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
