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
import { SPRING_SNAPPY, THEME } from "../theme";
import { useKenBurnsStyle } from "../components/SceneShell";

interface FullBleedSceneProps {
  scene: Scene;
}

/**
 * Full-bleed illustrated scene with smooth Ken Burns motion + animated bottom highlight bar.
 */
export const FullBleedScene: React.FC<FullBleedSceneProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kbStyle = useKenBurnsStyle(scene.motion);

  const barProgress = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: SPRING_SNAPPY,
  });

  const captionTag = scene.overlay_data?.caption_tag;
  const highlightText = scene.overlay_data?.highlight_text;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.colors.cream, overflow: "hidden" }}>
      {scene.image_path ? (
        <Img
          src={staticFile(scene.image_path)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            ...kbStyle,
          }}
        />
      ) : null}

      {/* Editorial highlight ribbon above captions */}
      {(captionTag || highlightText) && (
        <div
          style={{
            position: "absolute",
            left: 56,
            bottom: 162,
            display: "flex",
            alignItems: "stretch",
            border: THEME.border.ink,
            boxShadow: THEME.shadow.hard,
            borderRadius: 12,
            overflow: "hidden",
            transform: `translateX(${interpolate(barProgress, [0, 1], [-80, 0])}px)`,
            opacity: interpolate(barProgress, [0, 0.3], [0, 1], {
              extrapolateRight: "clamp",
            }),
            zIndex: 18,
          }}
        >
          {captionTag && (
            <div
              style={{
                backgroundColor: THEME.colors.terracotta,
                color: THEME.colors.white,
                fontFamily: THEME.fonts.display,
                fontSize: 22,
                fontWeight: 900,
                letterSpacing: "0.08em",
                padding: "14px 24px",
                display: "flex",
                alignItems: "center",
                borderRight: highlightText ? THEME.border.inkThin : "none",
              }}
            >
              {captionTag}
            </div>
          )}
          {highlightText && (
            <div
              style={{
                backgroundColor: THEME.colors.white,
                color: THEME.colors.ink,
                fontFamily: THEME.fonts.display,
                fontSize: 30,
                fontWeight: 900,
                padding: "14px 28px",
                display: "flex",
                alignItems: "center",
              }}
            >
              {highlightText}
            </div>
          )}
        </div>
      )}
    </AbsoluteFill>
  );
};
