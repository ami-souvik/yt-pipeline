import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import type { Storyboard } from "./types";
import { THEME } from "./theme";
import { PaperGrainOverlay } from "./components/PaperGrainOverlay";

export type ThumbnailProps = {
  storyboard: Storyboard;
};

/**
 * High-contrast 1280x720 YouTube thumbnail: hero editorial illustration + 3-4 word hook text.
 */
export const ThumbnailComposition: React.FC<ThumbnailProps> = ({ storyboard }) => {
  const heroImage =
    storyboard.scenes[0]?.image_path ||
    storyboard.scenes[storyboard.scenes.length - 1]?.image_path ||
    "";
  const hookWords = storyboard.thumbnail_hook_text.toUpperCase().split(/\s+/).filter(Boolean);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.slateDark,
        display: "flex",
        flexDirection: "row",
        alignItems: "stretch",
        overflow: "hidden",
      }}
    >
      {/* Bold diagonal yellow accent slash */}
      <div
        style={{
          position: "absolute",
          top: -120,
          left: -80,
          width: 720,
          height: 980,
          backgroundColor: THEME.colors.terracotta,
          transform: "rotate(-7deg)",
          borderRight: "10px solid #1F242D",
          zIndex: 1,
        }}
      />

      {/* Right side hero illustration framed cleanly */}
      <div
        style={{
          position: "absolute",
          right: -20,
          top: 34,
          bottom: 34,
          width: 660,
          borderRadius: 28,
          overflow: "hidden",
          border: "8px solid #1F242D",
          boxShadow: "14px 14px 0px #E5A831",
          backgroundColor: THEME.colors.cream,
          zIndex: 2,
          transform: "rotate(2deg)",
        }}
      >
        {heroImage ? (
          <Img
            src={staticFile(heroImage)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        ) : null}
      </div>

      {/* Left side ultra-punchy hook text */}
      <div
        style={{
          position: "relative",
          zIndex: 5,
          width: 640,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: "56px 40px 56px 56px",
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            backgroundColor: THEME.colors.mustard,
            color: THEME.colors.ink,
            fontFamily: THEME.fonts.display,
            fontSize: 22,
            fontWeight: 900,
            letterSpacing: "0.14em",
            textTransform: "uppercase",
            padding: "8px 20px",
            borderRadius: 10,
            border: "4px solid #1F242D",
            boxShadow: "5px 5px 0px #1F242D",
            marginBottom: 24,
          }}
        >
          {storyboard.persona_name.toUpperCase()}
        </div>

        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 10,
          }}
        >
          {hookWords.map((word, idx) => (
            <div
              key={`${word}-${idx}`}
              style={{
                fontFamily: THEME.fonts.display,
                fontSize: hookWords.length <= 3 ? 112 : 94,
                fontWeight: 900,
                lineHeight: 0.94,
                letterSpacing: "-0.04em",
                color: idx === hookWords.length - 1 ? THEME.colors.mustard : THEME.colors.white,
                textShadow: "7px 7px 0px #1F242D",
                WebkitTextStroke: "3px #1F242D",
              }}
            >
              {word}
            </div>
          ))}
        </div>

        <div
          style={{
            marginTop: 28,
            display: "inline-flex",
            alignSelf: "flex-start",
            backgroundColor: THEME.colors.white,
            color: THEME.colors.ink,
            border: "4px solid #1F242D",
            boxShadow: "5px 5px 0px #1F242D",
            borderRadius: 999,
            padding: "8px 22px",
            fontFamily: THEME.fonts.display,
            fontSize: 18,
            fontWeight: 900,
            letterSpacing: "0.06em",
          }}
        >
          THE UNTOLD STORY →
        </div>
      </div>

      <PaperGrainOverlay />
    </AbsoluteFill>
  );
};
