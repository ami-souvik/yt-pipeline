import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import type { Scene, Storyboard } from "./types";
import { THEME } from "./theme";
import { AudioMix } from "./components/AudioMix";
import { CaptionOverlay } from "./components/CaptionOverlay";
import { PaperGrainOverlay } from "./components/PaperGrainOverlay";
import { ChapterPill } from "./components/SceneShell";
import { FullBleedScene } from "./scenes/FullBleedScene";
import { SplitScreenScene } from "./scenes/SplitScreenScene";
import { StatCalloutScene } from "./scenes/StatCalloutScene";
import { TimelineScene } from "./scenes/TimelineScene";
import { QuoteBubbleScene } from "./scenes/QuoteBubbleScene";

const SceneRenderer: React.FC<{ scene: Scene }> = ({ scene }) => {
  switch (scene.layout) {
    case "split_screen":
      return <SplitScreenScene scene={scene} />;
    case "stat_callout":
      return <StatCalloutScene scene={scene} />;
    case "timeline":
      return <TimelineScene scene={scene} />;
    case "quote_bubble":
      return <QuoteBubbleScene scene={scene} />;
    case "full_bleed":
    default:
      return <FullBleedScene scene={scene} />;
  }
};

export type MainVideoProps = {
  storyboard: Storyboard;
};

export const MainVideo: React.FC<MainVideoProps> = ({ storyboard }) => {
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.colors.cream }}>
      {storyboard.scenes.map((scene) => {
        const fromFrame = Math.max(0, Math.round(scene.start_sec * fps));
        const endFrame = Math.max(fromFrame + 1, Math.round(scene.end_sec * fps));
        const durationInFrames = endFrame - fromFrame;
        const chapter = storyboard.chapters[scene.chapter_index];

        return (
          <Sequence
            key={scene.id}
            from={fromFrame}
            durationInFrames={durationInFrames}
            name={scene.id}
          >
            <SceneRenderer scene={scene} />
            {chapter ? (
              <ChapterPill
                chapterNumber={scene.chapter_index + 1}
                title={chapter.title}
              />
            ) : null}
          </Sequence>
        );
      })}

      {/* Synced word-by-word captions across the entire narration */}
      <CaptionOverlay words={storyboard.audio.words} wordsPerChunk={6} />

      {/* Subtle editorial paper texture */}
      <PaperGrainOverlay />

      {/* Voiceover (100%) + auto-ducked BGM (12%) + transition SFX */}
      <AudioMix audio={storyboard.audio} scenes={storyboard.scenes} />
    </AbsoluteFill>
  );
};
