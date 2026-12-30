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

interface TimelineSceneProps {
  scene: Scene;
}

/**
 * Animated horizontal timeline marker sliding into focus over editorial artwork.
 */
export const TimelineScene: React.FC<TimelineSceneProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kbStyle = useKenBurnsStyle(scene.motion);

  const trackProgress = spring({ frame, fps, config: SPRING_SNAPPY });
  const markerPop = spring({ frame: Math.max(0, frame - 8), fps, config: SPRING_BOUNCY });

  const year = scene.overlay_data?.year ?? "1970";
  const milestone = scene.overlay_data?.milestone ?? "Turning Point";
  const detail = scene.overlay_data?.detail ?? "";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.slateDark,
        overflow: "hidden",
      }}
    >
      {/* Dimmed background illustration */}
      {scene.image_path ? (
        <Img
          src={staticFile(scene.image_path)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: 0.42,
            ...kbStyle,
          }}
        />
      ) : null}

      {/* Top warm gradient scrim */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(22,27,36,0.55) 0%, rgba(22,27,36,0.25) 45%, rgba(22,27,36,0.88) 100%)",
        }}
      />

      {/* Centered horizontal animated timeline */}
      <div
        style={{
          position: "absolute",
          left: 88,
          right: 88,
          top: "38%",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 30,
        }}
      >
        {/* Horizontal ink rail */}
        <div
          style={{
            width: "100%",
            height: 12,
            backgroundColor: "rgba(255, 253, 248, 0.25)",
            borderRadius: 999,
            border: "2px solid #FFFDF8",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              width: `${interpolate(trackProgress, [0, 1], [0, 52])}%`,
              height: "100%",
              backgroundColor: THEME.colors.mustard,
            }}
          />
        </div>

        {/* Year marker pill */}
        <div
          style={{
            marginTop: -62,
            transform: `scale(${markerPop})`,
            backgroundColor: THEME.colors.mustard,
            color: THEME.colors.ink,
            border: THEME.border.inkThick,
            boxShadow: THEME.shadow.hardLg,
            borderRadius: 24,
            padding: "16px 48px",
            fontFamily: THEME.fonts.display,
            fontSize: 88,
            fontWeight: 900,
            letterSpacing: "-0.03em",
          }}
        >
          {year}
        </div>

        {/* Milestone card */}
        <div
          style={{
            backgroundColor: THEME.colors.white,
            color: THEME.colors.ink,
            border: THEME.border.ink,
            boxShadow: THEME.shadow.hardLg,
            borderRadius: 22,
            padding: "28px 52px",
            maxWidth: 1120,
            textAlign: "center",
            transform: `translateY(${interpolate(markerPop, [0, 1], [34, 0])}px)`,
            opacity: interpolate(markerPop, [0, 0.3], [0, 1], { extrapolateRight: "clamp" }),
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.display,
              fontSize: 44,
              fontWeight: 900,
              letterSpacing: "-0.02em",
            }}
          >
            {milestone}
          </div>
          {detail && (
            <div
              style={{
                marginTop: 10,
                fontFamily: THEME.fonts.display,
                fontSize: 24,
                fontWeight: 600,
                color: THEME.colors.muted,
              }}
            >
              {detail}
            </div>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};
