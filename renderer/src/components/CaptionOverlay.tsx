import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import type { WordTimestamp } from "../types";
import { THEME } from "../theme";

interface CaptionOverlayProps {
  words: WordTimestamp[];
  wordsPerChunk?: number;
}

/**
 * Word-by-word active-highlighted editorial captions synced to `audio.words`.
 */
export const CaptionOverlay: React.FC<CaptionOverlayProps> = ({
  words,
  wordsPerChunk = 6,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  const chunks = useMemo(() => {
    const groups: WordTimestamp[][] = [];
    for (let i = 0; i < words.length; i += wordsPerChunk) {
      groups.push(words.slice(i, i + wordsPerChunk));
    }
    return groups;
  }, [words, wordsPerChunk]);

  if (chunks.length === 0) {
    return null;
  }

  // Locate active chunk based on current playback time
  const activeChunk = chunks.find((chunk, idx) => {
    const start = chunk[0].start - 0.12;
    const nextStart =
      idx + 1 < chunks.length ? chunks[idx + 1][0].start - 0.04 : chunk[chunk.length - 1].end + 0.35;
    return currentSec >= start && currentSec < nextStart;
  });

  if (!activeChunk) {
    return null;
  }

  // Pick strictly one active word index so adjacent words never highlight simultaneously.
  let activeWordIdx = -1;
  for (let i = 0; i < activeChunk.length; i++) {
    const w = activeChunk[i];
    const nextStart = i + 1 < activeChunk.length ? activeChunk[i + 1].start : w.end + 0.2;
    if (currentSec >= w.start && currentSec < nextStart) {
      activeWordIdx = i;
      break;
    }
  }

  return (
    <div
      style={{
        position: "absolute",
        bottom: 42,
        left: 0,
        right: 0,
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        padding: "0 120px",
        zIndex: 40,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: "8px 12px",
          backgroundColor: "rgba(22, 27, 36, 0.92)",
          border: THEME.border.inkThin,
          boxShadow: THEME.shadow.hardSm,
          borderRadius: 16,
          padding: "14px 28px",
          maxWidth: 1460,
        }}
      >
        {activeChunk.map((w, idx) => {
          const isActive = idx === activeWordIdx;
          const isSpoken = activeWordIdx >= 0 ? idx < activeWordIdx : currentSec > w.end;
          return (
            <span
              key={`${w.start}-${idx}`}
              style={{
                fontFamily: THEME.fonts.display,
                fontSize: 34,
                fontWeight: isActive ? 900 : 700,
                lineHeight: 1.2,
                letterSpacing: "-0.01em",
                color: isActive
                  ? THEME.colors.ink
                  : isSpoken
                  ? THEME.colors.white
                  : "rgba(255, 253, 248, 0.72)",
                backgroundColor: isActive ? THEME.colors.mustard : "transparent",
                padding: isActive ? "2px 10px" : "2px 2px",
                borderRadius: 8,
                transition: "none",
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </div>
  );
};
